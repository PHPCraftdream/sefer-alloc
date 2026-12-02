//! Task #223: a Small route registration must no longer zero-fill the whole
//! `SmallSidecar` through the allocator (the task #256 tile-record array
//! grew the struct: all 4,096 pending words, 1,024 leaf-slot pointers, 64
//! chunk pointers, 16 presence words AND 4,096 `AtomicU16` tile records sit
//! inside it). The default backing is an
//! OS-zeroed anonymous VM span (`SmallSidecarBacking::Vmem`); the observed
//! initial state is the same documented all-zero pattern, and the
//! `sidecar_backing_counts_for_test` oracle proves the new path is taken
//! while the full-struct zero-fill `System` allocation (the historical
//! calloc-shaped path) does not happen. The `System` fallback is exercised
//! explicitly via `fail_vmem_reserve_for_test`, and producer
//! publish/issue + owner scan/drain traffic runs end to end on many
//! vmem-backed routes.
//!
//! ## Counterfactual sensitivity (the explicit-fill oracle)
//!
//! The byte-content assertions alone CANNOT go red if someone reintroduces
//! a full userspace zero-fill on the VM path (an unconditional
//! `write_bytes` leaves the bytes zero and the backing/heap counters
//! untouched). `SmallSidecar::explicit_sidecar_fill_words_for_test` — a
//! relaxed library counter bumped at EVERY userspace zero-fill site of the
//! sidecar payload (the `#[cfg(miri)]` full-span `write_bytes` in
//! `allocate`, and `initialize_at`'s per-word pending construction) — is
//! the oracle that does: on the VM path (non-miri) its delta across a
//! registration cycle must be EXACTLY 0, and on the forced heap-fallback
//! path (and on miri, on the VM path) it must be > 0.
#![cfg(all(
    feature = "production",
    feature = "internals",
    feature = "bench-internals"
))]

use core::mem::size_of;
use std::sync::Mutex;

use sefer_alloc::registry::segment_route::{
    RouteDirectory, RouteKind, RouteRegistration, SmallSidecar,
};

const SEGMENT: usize = 4 * 1024 * 1024;
const GRANULES: usize = 262_144;
const MIN_BLOCK: usize = 16;
const WORDS: usize = 4096; // SidecarBitmap::WORDS: one u64 per 64 granules
const LEAVES: usize = 1024; // ClassLeaves leaf slots (4 KiB leaf / 16 B granule)
const PRESENT_WORDS: usize = 16; // ClassLeaves::PRESENT_WORDS (LEAVES / 64)
const CHUNKS: usize = 64; // ClassLeaves slab chunks (LEAVES / 16 chunk leaves)

/// Serialization mechanism for ALL counter-snapshot assertions in this
/// file: the counters (`sidecar_backing_counts_for_test`,
/// `explicit_sidecar_fill_words_for_test`, `slab_release_counts_for_test`,
/// `system_totals_for_test`) are PROCESS-lifetime relaxed statics shared with the rest of the test
/// binary, and libtest runs `#[test]` fns on parallel worker threads —
/// without a lock, another test's registration interleaves between a
/// snapshot and its matching delta read and contaminates the delta. The
/// `TEST_LOCK` mutex is the shared guard: every test in this file that
/// takes a counter snapshot holds it for the WHOLE body, so the deltas
/// observe only this test's own sidecar events.
static TEST_LOCK: Mutex<()> = Mutex::new(());

/// EXHAUSTIVE all-zero observations over a sidecar whose storage was
/// recycled dirty memory (the `poison` trick from
/// `r6_b4_sidecar_registration_zero_state`): EVERY pending word (all 4096,
/// all bits clear), EVERY class code (all 262144 granules: None /
/// never-issued), every leaf-presence word (all zero), every mixed-leaf
/// slot (all null) and every chunk slot (all null). Under miri a reduced
/// sample keeps the same shape at a checked budget.
fn assert_zero_state(directory: &RouteDirectory, root: *mut u8, sidecar: &SmallSidecar) {
    assert_eq!(sidecar.mixed_leaves_for_test(), 0);
    // The pin's `pending_for_test` probe is used only by the miri sample.
    #[allow(unused_variables)]
    let pin = directory.lookup(root).unwrap();
    #[cfg(not(miri))]
    {
        // Every pending word: all bits clear.
        for word in 0..WORDS {
            assert_eq!(
                sidecar.pending_word_for_test(word),
                0,
                "pending word {word} not all-zero"
            );
        }
        // Every leaf-presence word: all bits clear.
        for word in 0..PRESENT_WORDS {
            assert_eq!(
                sidecar.leaf_presence_word_for_test(word),
                0,
                "presence word {word} not all-zero"
            );
        }
        // Every mixed-leaf slot: null pointer.
        for leaf in 0..LEAVES {
            assert_eq!(
                sidecar.mixed_leaf_slot_addr_for_test(leaf),
                0,
                "mixed slot {leaf} not null"
            );
        }
        // Every chunk slot: null pointer.
        for chunk in 0..CHUNKS {
            assert_eq!(
                sidecar.chunk_slot_addr_for_test(chunk),
                0,
                "chunk slot {chunk} not null"
            );
        }
        // Every class code: never issued (None).
        for granule in 0..GRANULES {
            let offset = (granule * MIN_BLOCK) as u32;
            assert_eq!(sidecar.class_at_for_test(offset), None, "class {granule}");
        }
    }
    #[cfg(miri)]
    {
        // Reduced sample under miri (same shape, checked budget): a
        // handful of pending words, presence words, slots and class codes.
        for word in [0usize, 1, WORDS / 2, WORDS - 1] {
            assert_eq!(
                sidecar.pending_word_for_test(word),
                0,
                "pending word {word}"
            );
        }
        for word in [0usize, PRESENT_WORDS / 2, PRESENT_WORDS - 1] {
            assert_eq!(
                sidecar.leaf_presence_word_for_test(word),
                0,
                "presence word {word}"
            );
        }
        for leaf in [0usize, 1, LEAVES / 2, LEAVES - 1] {
            assert_eq!(
                sidecar.mixed_leaf_slot_addr_for_test(leaf),
                0,
                "mixed {leaf}"
            );
        }
        for chunk in [0usize, CHUNKS / 2, CHUNKS - 1] {
            assert_eq!(sidecar.chunk_slot_addr_for_test(chunk), 0, "chunk {chunk}");
        }
        for granule in [0usize, 1, GRANULES / 2, GRANULES - 1] {
            let offset = (granule * MIN_BLOCK) as u32;
            let addr = root.with_addr(root.addr() + offset as usize);
            assert!(!pin.pending_for_test(addr), "pending bit {granule}");
            assert_eq!(sidecar.class_at_for_test(offset), None, "class {granule}");
        }
    }
}

fn register_small<'a>(directory: &'a RouteDirectory, root: *mut u8) -> RouteRegistration<'a> {
    // SAFETY: root is a live, SEGMENT-aligned reservation and the route
    // pointer is inside it, matching `register`'s contract.
    unsafe { directory.register(root, SEGMENT, root, 9, RouteKind::Small) }.unwrap()
}

fn seg_reservation() -> aligned_vmem::Reservation {
    aligned_vmem::reserve_aligned(SEGMENT, SEGMENT).unwrap()
}

/// Path-activation oracle + EXHAUSTIVE all-zero observations on the default
/// (OS-zeroed span) path. Counterfactuals: (1) on the historical path the
/// registration made ONE System allocation of exactly
/// `size_of::<SmallSidecar>()` bytes (and zero-filled them), so the
/// unchanged System totals and the unchanged HEAP counter pair would be
/// red; (2) if the VM branch were changed to ALSO run a userspace zero-fill
/// (an unconditional full `write_bytes`), the byte contents and all other
/// counters would still pass — but `explicit_sidecar_fill_words_for_test`
/// would move off exactly 0 and this test would go red (under miri the
/// oracle instead demands a nonzero delta: the System-backed VM path there
/// fills explicitly through the single `explicit_zero_fill_words`
/// operation).
#[test]
fn vmem_backed_registration_skips_full_zero_fill() {
    let _guard = TEST_LOCK.lock().unwrap();
    let system_before = SmallSidecar::system_totals_for_test();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let fill_before = SmallSidecar::explicit_sidecar_fill_words_for_test();
    let directory = RouteDirectory::new();
    let reservation = seg_reservation();
    let root = reservation.as_ptr();
    // Recycled-dirty-memory pressure: free a poisoned same-size System
    // block immediately before registration, so a skipped initialization
    // would surface as observable garbage, not page-luck zeros.
    let poison = vec![0xA5_u8; size_of::<SmallSidecar>()];
    drop(poison);
    let route = register_small(&directory, root);
    let counts_after = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(counts_after.0 - counts_before.0, 1, "OS-zeroed path taken");
    assert_eq!(counts_after.2, counts_before.2, "heap fallback NOT taken");
    assert_eq!(counts_after.3, counts_before.3);
    let fill_registered = SmallSidecar::explicit_sidecar_fill_words_for_test();
    // ONE oracle, TWO correct cfg arms: under a real OS backend the VM span
    // path runs NO userspace fill (delta exactly 0); under miri the
    // System-backed VM path runs `explicit_zero_fill_words` and MUST move
    // the counter — a nonzero native delta, or a zero miri delta, is the
    // regression this oracle exists for.
    #[cfg(not(miri))]
    assert_eq!(
        fill_registered, fill_before,
        "explicit zero-fill counter MUST stay untouched on the OS-zeroed \
         path (nonzero here = a userspace fill was (re)introduced)"
    );
    #[cfg(miri)]
    assert!(
        fill_registered > fill_before,
        "miri's System-backed VM path must fill explicitly and account for \
         it (zero delta = the fill oracle lost its fill site)"
    );
    let system_after = SmallSidecar::system_totals_for_test();
    assert_eq!(
        system_after, system_before,
        "no System request at all for the sidecar (old path: +1 alloc of the full size)"
    );
    assert_zero_state(&directory, root, route.small_sidecar().unwrap());
    drop(route);
    let counts_released = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_released.1 - counts_after.1,
        1,
        "span released exactly once"
    );
    assert_eq!(counts_released.3, counts_after.3);
    assert_eq!(SmallSidecar::system_totals_for_test(), system_before);
    assert_eq!(
        SmallSidecar::explicit_sidecar_fill_words_for_test(),
        fill_registered,
        "release must not fill either"
    );
}

/// The `System` fallback (forced via `fail_vmem_reserve_for_test`) keeps the
/// historical contract exactly: full in-place zero construction over
/// possibly-recycled dirty storage, System totals +one allocation of the
/// full sidecar size, release balances it. Counterfactual: the
/// explicit-fill counter MUST move on this path (delta exactly
/// `SidecarBitmap::WORDS` pending words) — a fallback that silently skipped
/// its zero construction would leave recycled garbage and a zero delta.
#[test]
fn heap_fallback_constructs_full_zero_state() {
    let _guard = TEST_LOCK.lock().unwrap();
    let system_before = SmallSidecar::system_totals_for_test();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let fill_before = SmallSidecar::explicit_sidecar_fill_words_for_test();
    SmallSidecar::fail_vmem_reserve_for_test(1);
    let directory = RouteDirectory::new();
    let reservation = seg_reservation();
    let root = reservation.as_ptr();
    let poison = vec![0xA5_u8; size_of::<SmallSidecar>()];
    drop(poison);
    let route = register_small(&directory, root);
    SmallSidecar::fail_vmem_reserve_for_test(0);
    let counts_after = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(counts_after.2 - counts_before.2, 1, "heap fallback taken");
    assert_eq!(counts_after.0, counts_before.0, "vmem path skipped");
    let fill_after = SmallSidecar::explicit_sidecar_fill_words_for_test();
    assert!(
        fill_after > fill_before,
        "explicit-fill counter must move on the heap fallback \
         (zero delta = the fallback skipped its zero construction)"
    );
    let system_after = SmallSidecar::system_totals_for_test();
    assert_eq!(system_after.0 - system_before.0, size_of::<SmallSidecar>());
    assert_eq!(system_after.1 - system_before.1, 0);
    assert_eq!(system_after.3 - system_before.3, 1);
    assert_zero_state(&directory, root, route.small_sidecar().unwrap());
    drop(route);
    let counts_released = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_released.3 - counts_after.3,
        1,
        "heap free exactly once"
    );
    assert_eq!(counts_released.1, counts_after.1);
    let system_released = SmallSidecar::system_totals_for_test();
    assert_eq!(
        system_released.2 - system_after.2,
        size_of::<SmallSidecar>()
    );
    assert_eq!(system_released.4 - system_after.4, 1);
}

/// Producers publish / the OWNER drains, end to end, on many vmem-backed
/// routes — through the REAL protocol, not owner-local `AllocCore::dealloc`:
/// each segment registers a Small route on the new path, the producer
/// issues blocks via the route pin's `publish_small` (terminal publication),
/// and the OWNER scans/drains the sidecar bitmap and gets the published
/// frees back exactly once.
#[test]
fn vmem_backed_routes_publish_and_drain_on_many_segments() {
    let _guard = TEST_LOCK.lock().unwrap();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let fill_before = SmallSidecar::explicit_sidecar_fill_words_for_test();
    let iters = if cfg!(miri) { 2 } else { 16 };
    // Blocks each segment's producer issues + publishes, in issue order.
    const OFFSETS: [u32; 4] = [0, 16, 4096, 2 * 4096 + 16];
    for i in 0..iters {
        let directory = RouteDirectory::new();
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        let route = register_small(&directory, root);
        assert_eq!(
            SmallSidecar::sidecar_backing_counts_for_test().0 - counts_before.0,
            i + 1,
            "segment {i}: registration took the OS-zeroed path"
        );
        let sidecar = route.small_sidecar().unwrap();
        // Producer issue path (RouteRegistration → owner class leaves +
        // bitmap).
        for (j, offset) in OFFSETS.iter().enumerate() {
            let class = j as u8 % 3;
            assert!(
                route.prepare_small(*offset, class),
                "segment {i} prepare {offset}"
            );
            assert!(
                route.issue_small(*offset, class),
                "segment {i} issue {offset}"
            );
        }
        // Producer terminal publication through the ROUTE PIN (the real
        // foreign-free entry: directory lookup by block address, then the
        // pin's `publish_small`).
        for offset in OFFSETS {
            let pin = directory
                .lookup(root.with_addr(root.addr() + offset as usize))
                .expect("issued block must route to its segment");
            // SAFETY: each offset was issued once above and is transferred
            // exactly once here.
            assert!(
                unsafe { pin.publish_small(offset) },
                "segment {i} publish {offset}"
            );
        }
        // OWNER drain path: scan the sidecar bitmap and collect the
        // published frees exactly once, in bitmap order.
        let mut scan = sidecar
            .scan((OFFSETS[3] as usize + MIN_BLOCK).next_power_of_two())
            .unwrap();
        let mut records = Vec::new();
        while let Some(mut cut) = scan.next_cut() {
            while let Some(record) = cut.pop() {
                records.push((record.offset, record.class));
            }
        }
        let mut expected: Vec<(u32, u8)> = OFFSETS
            .iter()
            .enumerate()
            .map(|(j, o)| (*o, j as u8 % 3))
            .collect();
        expected.sort();
        records.sort();
        assert_eq!(records, expected, "segment {i}: drained frees");
        drop(scan);
        // Dropping the registration (last owner reference) unlinks and
        // releases the OS-zeroed span exactly once.
        drop(route);
        assert!(
            directory.lookup(root).is_none(),
            "segment {i}: route removed after last owner reference"
        );
    }
    let counts_after = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_after.0 - counts_before.0,
        iters,
        "every segment registration took the OS-zeroed path"
    );
    assert_eq!(counts_after.2, counts_before.2, "no heap fallback");
    assert_eq!(
        counts_after.1 - counts_before.1,
        iters,
        "each dropped route released its span exactly once"
    );
    assert_eq!(counts_after.3, counts_before.3);
    // Same two-cfg oracle as `vmem_backed_registration_skips_full_zero_fill`:
    // native — no fill anywhere in the cycle; miri — exactly the per-
    // registration explicit fill (iters segments, each one fill operation).
    #[cfg(not(miri))]
    assert_eq!(
        SmallSidecar::explicit_sidecar_fill_words_for_test(),
        fill_before,
        "no userspace zero-fill across the whole many-segment cycle"
    );
    #[cfg(miri)]
    assert!(
        SmallSidecar::explicit_sidecar_fill_words_for_test() > fill_before,
        "miri: each of the {iters} registrations must fill its span explicitly"
    );
}

/// Counterfactual: using the 4 KiB floor rather than runtime geometry fails 16/64 KiB expectations;
/// removing the slab-fit guard permits an overlarge rounded span to be treated as poolable.
#[test]
fn slab_geometry_uses_runtime_pages_and_declines_oversize() {
    const SLAB: usize = 2 * 1024 * 1024;
    let bytes = size_of::<SmallSidecar>();
    for page in [4 * 1024, 16 * 1024, 64 * 1024] {
        let expected = bytes.checked_add(page - 1).unwrap() & !(page - 1);
        let span = SmallSidecar::slab_span_geometry_for_test(bytes, page).unwrap();
        assert_eq!(span, expected, "page size {page}");
        assert!(span <= SLAB, "sidecar span must fit the slab");
        let slab_base = SLAB;
        for index in 0..4 {
            let start = slab_base + index * span;
            assert_eq!(start % page, 0, "span {index}, page size {page}");
            if index > 0 {
                assert_eq!(start - span, slab_base + (index - 1) * span);
            }
        }
    }
    assert_eq!(
        SmallSidecar::slab_span_geometry_for_test(SLAB + 1, 64 * 1024),
        None,
        "a rounded geometry larger than the 2 MiB slab must decline pooling"
    );
    assert_eq!(
        SmallSidecar::slab_span_geometry_for_test(usize::MAX, 64 * 1024),
        None,
        "rounding overflow must decline pooling"
    );
}

/// Capability-gated, isolated refusal oracle. Counterfactuals: if the test hook is removed/ignored on
/// a supported host, the slab activation assertion fails; routing registrations away from private VM
/// spans fails the VM/slab/address/counter oracles, and skipping zero initialization fails the
/// exhaustive per-sidecar `assert_zero_state` reads. The child isolates process-wide monotone
/// `SPANS.refused` while the parent's probe stays independent of pool diagnostics.
#[cfg(all(not(miri), target_os = "linux"))]
#[test]
fn slab_advice_refusal_keeps_private_spans_zeroed() {
    const CHILD_ENV: &str = "SEFER_P223_SLAB_REFUSAL_CHILD";
    if std::env::var_os(CHILD_ENV).is_none() {
        if !supports_advised_slab_release() {
            return;
        }
        let output = std::process::Command::new(std::env::current_exe().expect("test executable"))
            .args([
                "--exact",
                "slab_advice_refusal_keeps_private_spans_zeroed",
                "--nocapture",
            ])
            .env(CHILD_ENV, "1")
            .output()
            .expect("run isolated slab-refusal child");
        assert!(
            output.status.success(),
            "isolated slab-refusal child failed\nstdout:\n{}\nstderr:\n{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        return;
    }

    assert!(
        supports_advised_slab_release(),
        "the isolated child must retain the independent OS capability probe"
    );
    let _guard = TEST_LOCK.lock().unwrap();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let slab_before = SmallSidecar::slab_backed_sidecars_for_test();
    assert_eq!(
        slab_before, 0,
        "isolated child starts with no slab-backed sidecars"
    );
    // Isolated process: SPANS.refused is process-wide and monotone. The first
    // threshold-crossing slab advice attempt must be treated as refused.
    SmallSidecar::refuse_slab_advice_for_test(1);
    const N: usize = 8;
    let directory = RouteDirectory::new();
    let mut reservations = Vec::with_capacity(N);
    let mut routes = Vec::with_capacity(N);
    let mut addresses = Vec::with_capacity(N);
    for _ in 0..N {
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        let route = register_small(&directory, root);
        let sidecar = route.small_sidecar().unwrap();
        addresses.push(std::ptr::from_ref(sidecar) as usize);
        assert_zero_state(&directory, root, sidecar);
        routes.push(route);
        reservations.push(reservation);
    }
    let counts_registered = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_registered.0 - counts_before.0,
        N,
        "all registrations are VM-backed"
    );
    assert_eq!(counts_registered.2, counts_before.2, "no System fallback");
    assert_eq!(
        SmallSidecar::slab_backed_sidecars_for_test(),
        slab_before,
        "forced first slab-advice refusal keeps every registration on a private VM span; without the hook, a supported host activates the slab and this assertion fails"
    );
    addresses.sort_unstable();
    assert!(
        addresses.windows(2).all(|pair| pair[0] != pair[1]),
        "every live sidecar must have a distinct private span address"
    );
    drop(routes);
    let counts_released = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_released.1 - counts_before.1,
        N,
        "every VM registration is released"
    );
    assert_eq!(counts_released.3, counts_before.3, "no heap release");
    assert_eq!(
        counts_released.0 - counts_before.0,
        counts_released.1 - counts_before.1,
        "private VM registration and release counters balance"
    );
    drop(reservations);
}

#[cfg(all(not(miri), target_os = "linux"))]
#[test]
fn slab_zero_probe_failure_keeps_private_spans_zeroed() {
    const CHILD_ENV: &str = "SEFER_P223_SLAB_ZERO_PROBE_CHILD";
    if std::env::var_os(CHILD_ENV).is_none() {
        if !supports_advised_slab_release() {
            return;
        }
        let output = std::process::Command::new(std::env::current_exe().expect("test executable"))
            .args([
                "--exact",
                "slab_zero_probe_failure_keeps_private_spans_zeroed",
                "--nocapture",
            ])
            .env(CHILD_ENV, "1")
            .output()
            .expect("run isolated slab-zero-probe child");
        assert!(
            output.status.success(),
            "isolated slab-zero-probe child failed\nstdout:\n{}\nstderr:\n{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        return;
    }

    assert!(
        supports_advised_slab_release(),
        "the isolated child must retain the independent OS capability probe"
    );
    let _guard = TEST_LOCK.lock().unwrap();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let slab_before = SmallSidecar::slab_backed_sidecars_for_test();
    assert_eq!(
        slab_before, 0,
        "isolated child starts with no slab-backed sidecars"
    );
    SmallSidecar::fail_slab_zero_probe_for_test(1);
    const N: usize = 8;
    let directory = RouteDirectory::new();
    let mut reservations = Vec::with_capacity(N);
    let mut routes = Vec::with_capacity(N);
    let mut addresses = Vec::with_capacity(N);
    for _ in 0..N {
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        let route = register_small(&directory, root);
        let sidecar = route.small_sidecar().unwrap();
        addresses.push(std::ptr::from_ref(sidecar) as usize);
        assert_zero_state(&directory, root, sidecar);
        routes.push(route);
        reservations.push(reservation);
    }
    let counts_registered = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_registered.0 - counts_before.0,
        N,
        "all registrations are VM-backed"
    );
    assert_eq!(counts_registered.2, counts_before.2, "no System fallback");
    assert_eq!(
        SmallSidecar::slab_backed_sidecars_for_test(),
        slab_before,
        "a failed first-page zero-state probe keeps every registration on a private VM span; removing the probe leaves the injected fault unused and activates the slab on a supported host"
    );
    addresses.sort_unstable();
    assert!(
        addresses.windows(2).all(|pair| pair[0] != pair[1]),
        "every live sidecar must have a distinct private span address"
    );
    drop(routes);
    let counts_released = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_released.1 - counts_before.1,
        N,
        "every VM registration is released"
    );
    assert_eq!(counts_released.3, counts_before.3, "no heap release");
    assert_eq!(
        counts_released.0 - counts_before.0,
        counts_released.1 - counts_before.1,
        "private VM registration and release counters balance"
    );
    drop(reservations);
}

#[cfg(all(not(miri), target_os = "linux"))]
fn supports_advised_slab_release() -> bool {
    const PAGE: usize = 4 * 1024;
    const SLAB: usize = 2 * 1024 * 1024;
    if aligned_vmem::page_size() != PAGE {
        return false;
    }
    let Some(slab_probe) = aligned_vmem::reserve_aligned(SLAB, SLAB) else {
        return false;
    };
    if !slab_probe.advise_huge_pages() {
        return false;
    }
    let span = match SmallSidecar::slab_span_geometry_for_test(size_of::<SmallSidecar>(), PAGE) {
        Some(span) => span,
        None => return false,
    };
    let start = 3 * span;
    let end = start + span;
    if end > SLAB {
        return false;
    }
    // SAFETY: the probe reservation is private to this function and covers [0, SLAB): the sentinel
    // byte is mapped and exclusively owned.
    let sentinel = unsafe { slab_probe.as_ptr().add(start) };
    unsafe { sentinel.write_volatile(0xA5) };
    let advised = matches!(
        unsafe { aligned_vmem::try_decommit(slab_probe.as_ptr(), start, end) },
        Ok(aligned_vmem::DecommitOutcome::Advised)
    );
    // The postcondition the pool probes at its first slab: an accepted request is not proof of a
    // discard (qemu user mode answers success without discarding), so the byte must read back zero.
    advised && unsafe { sentinel.read_volatile() } == 0
}

/// Task #252: while at least 4 VM-backed sidecars are alive, a new sidecar span is carved from a
/// 2 MiB huge-page slab pool (`SmallSidecarBacking::Slab`) instead of a private mapping: no
/// per-segment `mmap` and one huge fault per slab instead of about ten 4 KiB faults per sidecar in
/// a dense heap. A released span is discarded to the OS (zero-fill on the next touch) and recycled,
/// so the next registration observes the documented all-zero initial state as on a fresh mapping.
///
/// Oracles (each fails on the pre-#252 tree or on a broken pool): path activation —
/// `slab_backed_sidecars_for_test` moves by exactly the number of registrations that found at least
/// the threshold of VM-backed sidecars alive (zero on the old tree); recycle — the span of
/// a released slab sidecar is the one the next registration receives (LIFO free list), and every
/// pending word, leaf slot and class code reads zero after the previous owner dirtied it (a recycled
/// span that skipped its zeroing fails the exhaustive read); balance — every registration is released
/// exactly once (the existing VM counter pair). The advised-release oracle below runs only after a
/// runtime 4 KiB page check, a slab-huge-advice probe, and actual decommit probe over the 4 KiB
/// rounded span geometry return advised. Counterfactual: mutating the release endpoint to
/// `start + span - 1` makes its range malformed, so advised stays flat and memset increments instead.
#[cfg(all(not(miri), target_os = "linux"))]
#[test]
fn dense_heap_sidecars_come_from_the_slab_and_recycle_zeroed() {
    if !supports_advised_slab_release() {
        return;
    }
    // `SLAB_FROM_SIDECAR` of `small_sidecar_backing.rs`.
    const SLAB_THRESHOLD: usize = 4;
    const N: usize = 8;
    let _guard = TEST_LOCK.lock().unwrap();
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let slab_before = SmallSidecar::slab_backed_sidecars_for_test();
    let directory = RouteDirectory::new();
    let mut reservations = Vec::new();
    let mut routes = Vec::new();
    for _ in 0..N {
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        routes.push(register_small(&directory, root));
        reservations.push(reservation);
    }
    let counts_dense = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_dense.0 - counts_before.0,
        N,
        "every registration is VM-backed"
    );
    let live_before = counts_before.0.saturating_sub(counts_before.1);
    let expected_slab = (0..N).filter(|i| live_before + i >= SLAB_THRESHOLD).count();
    assert!(expected_slab >= 1, "the run must cross the slab threshold");
    assert_eq!(
        SmallSidecar::slab_backed_sidecars_for_test() - slab_before,
        expected_slab,
        "registrations past the threshold take slab spans, earlier ones private spans"
    );
    assert_eq!(counts_dense.2, counts_before.2, "no System fallback");

    // Dirty the last (slab) sidecar through the real issue path, then release it.
    let last = routes.pop().unwrap();
    let addr = std::ptr::from_ref(last.small_sidecar().unwrap()) as usize;
    let release_before = SmallSidecar::slab_release_counts_for_test();
    // Task #256 tile-record dirtying: the EXACT 1 KiB class (pinned against
    // the real class table, not assumed) is tile-mode
    // (`block_size(class) >= 1024`), so issuing at offset 1024 stores a
    // tile record at `tiles[1]` — offset 1024 = granule 1024 / MIN_BLOCK 16
    // = 64, tile 64 / TILE_GRANULES 64 = 1, tile-local granule 0 — and
    // promotes NO leaf. A recycled span that skipped its zeroing would
    // serve this stale tile-class answer to the next owner.
    let tile_class =
        sefer_alloc::SegmentLayout::class_for(1024, 16).expect("1 KiB tile class") as u8;
    assert_eq!(
        sefer_alloc::SegmentLayout::SIZE_CLASS_TABLE[usize::from(tile_class)],
        1024,
        "the class must be the EXACT 1 KiB class, not the next larger one"
    );
    const TILE_OFFSET: u32 = 1024; // granule 64 → tile 1, tile-local granule 0
    assert!(last.prepare_small(TILE_OFFSET, tile_class), "tile prepare");
    assert!(last.issue_small(TILE_OFFSET, tile_class), "tile issue");
    assert_eq!(
        last.small_sidecar().unwrap().class_at_for_test(TILE_OFFSET),
        Some(tile_class),
        "tile record live before the release"
    );
    for (j, offset) in [0u32, 16, 4096, 2 * 4096 + 16].iter().enumerate() {
        let class = j as u8 % 3;
        assert!(last.prepare_small(*offset, class), "prepare {offset}");
        assert!(last.issue_small(*offset, class), "issue {offset}");
    }
    drop(last);
    let release_after = SmallSidecar::slab_release_counts_for_test();
    assert_eq!(
        release_after.0 - release_before.0,
        1,
        "the capability-probed runtime-page slab span release must be advised"
    );
    assert_eq!(
        release_after.1, release_before.1,
        "a well-formed advised release must not take the memset fallback"
    );
    let reservation = reservations.pop().unwrap();
    let root = reservation.as_ptr();
    let reused = register_small(&directory, root);
    assert_eq!(
        std::ptr::from_ref(reused.small_sidecar().unwrap()) as usize,
        addr,
        "the released slab span is recycled first (LIFO free list)"
    );
    let reused_sidecar = reused.small_sidecar().unwrap();
    // Exact stale-tile-code check at the MATCHING tile (offset 1024 → tile
    // 1): the recycled span must hold NO tile-class answer at the tile the
    // previous owner dirtied. `assert_zero_state` below already scans all
    // 262144 granules through the tile-first `encoded` reader (on a fresh
    // layer that scan alone is exhaustive), but this pins the recycled tile
    // exactly, independent of the scan's granularity.
    assert_eq!(
        reused_sidecar.class_at_for_test(TILE_OFFSET),
        None,
        "the recycled span must not serve the previous owner's 1 KiB tile-class answer"
    );
    assert_zero_state(&directory, root, reused_sidecar);
    drop(reused);
    drop(reservation);
    drop(routes);
    drop(reservations);
    let counts_end = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_end.1 - counts_before.1,
        counts_end.0 - counts_before.0,
        "every VM-backed registration is released exactly once"
    );
}

/// Task #267: the slab threshold reads ONE process-wide live VM-backed sidecar counter, so sidecars
/// held simultaneously by five SEPARATE `RouteDirectory` instances — each directory holding exactly
/// one live sidecar, i.e. as sparse as a dedicated small heap — jointly cross the
/// `SLAB_FROM_SIDECAR` threshold: the first four live VM-backed sidecars produce zero slab-backed
/// registrations and the fifth produces exactly one. Naming caveat: a `RouteDirectory` is the
/// public owner boundary for route registrations, not itself a heap object; the sidecar backing
/// pool is process-global, so a per-directory registration is the closest public representation
/// of a sidecar owned by a distinct small heap — which is exactly what the process-wide counter
/// must aggregate. Counterfactuals: (1) per-directory (or per-heap) counting would see at most
/// one live sidecar per directory — below the threshold of 4 everywhere — so NO slab-backed
/// registration would occur and the fifth registration would stay on a private span, red here;
/// (2) the replaced estimate subtracted two INDEPENDENT Relaxed monotone diagnostic loads
/// (`VMEM_BACKED_SIDECARS` minus `VMEM_SIDECAR_RELEASES`), which is not a single snapshot — a
/// concurrent registration or release between the two loads makes the estimate stale, while the
/// dedicated live counter is read with exactly one load. The isolated child keeps the monotone
/// process-wide pool state (`SPANS`, advice refusal) out of the parent process, and the child
/// re-runs the independent OS capability probe: real 4 KiB pages, slab `advise_huge_pages`, and
/// an actual advised-decommit probe over the rounded span geometry.
#[cfg(all(not(miri), target_os = "linux"))]
#[test]
fn slab_threshold_counts_sidecars_process_wide_across_directories() {
    const CHILD_ENV: &str = "SEFER_P223_SLAB_PROCESS_WIDE_CHILD";
    if std::env::var_os(CHILD_ENV).is_none() {
        if !supports_advised_slab_release() {
            return;
        }
        let output = std::process::Command::new(std::env::current_exe().expect("test executable"))
            .args([
                "--exact",
                "slab_threshold_counts_sidecars_process_wide_across_directories",
                "--nocapture",
            ])
            .env(CHILD_ENV, "1")
            .output()
            .expect("run isolated process-wide-threshold child");
        assert!(
            output.status.success(),
            "isolated process-wide-threshold child failed\nstdout:\n{}\nstderr:\n{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        return;
    }

    assert!(
        supports_advised_slab_release(),
        "the isolated child must retain the independent OS capability probe"
    );
    let _guard = TEST_LOCK.lock().unwrap();
    // `SLAB_FROM_SIDECAR` of `small_sidecar_backing.rs`.
    const SLAB_THRESHOLD: usize = 4;
    const N: usize = 5;
    let counts_before = SmallSidecar::sidecar_backing_counts_for_test();
    let live_before = SmallSidecar::live_vmem_backed_sidecars_for_test();
    let slab_before = SmallSidecar::slab_backed_sidecars_for_test();
    let directories: Vec<RouteDirectory> = (0..N).map(|_| RouteDirectory::new()).collect();
    let mut reservations = Vec::with_capacity(N);
    let mut routes = Vec::with_capacity(N);
    for (i, directory) in directories.iter().enumerate() {
        let reservation = seg_reservation();
        let root = reservation.as_ptr();
        routes.push(register_small(directory, root));
        reservations.push(reservation);
        // The live counter is the threshold input: exactly i + 1 VM-backed sidecars are alive
        // process-wide, across all five directories.
        assert_eq!(
            SmallSidecar::live_vmem_backed_sidecars_for_test() - live_before,
            i + 1,
            "the dedicated live counter tracks every VM-backed registration process-wide"
        );
        // The threshold input is the live count BEFORE the registration (`i`): registrations
        // 1..=4 (i < SLAB_THRESHOLD) stay on private spans; the fifth (i == SLAB_THRESHOLD)
        // takes a slab span.
        let expected_slab = usize::from(i >= SLAB_THRESHOLD);
        assert_eq!(
            SmallSidecar::slab_backed_sidecars_for_test() - slab_before,
            expected_slab,
            "with {i} prior live sidecars across separate directories the registration must {} \
             the slab pool; per-directory counting would keep every directory below the threshold",
            if expected_slab == 1 {
                "take a span from"
            } else {
                "avoid"
            }
        );
    }
    let counts_registered = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_registered.0 - counts_before.0,
        N,
        "all five registrations are VM-backed"
    );
    assert_eq!(counts_registered.2, counts_before.2, "no System fallback");
    drop(routes);
    drop(directories);
    drop(reservations);
    let counts_end = SmallSidecar::sidecar_backing_counts_for_test();
    assert_eq!(
        counts_end.1 - counts_before.1,
        counts_end.0 - counts_before.0,
        "every VM-backed registration is released exactly once"
    );
    assert_eq!(counts_end.3, counts_before.3, "no heap release");
    assert_eq!(
        SmallSidecar::live_vmem_backed_sidecars_for_test(),
        live_before,
        "the live counter returns to its baseline after the matching owner releases"
    );
}
