//! `large-region`, mode `Auto`: the density gate in front of the regions (P654
//! design sections 2.6 and 2.7). The heap cases need 64-bit Linux with THP
//! `madvise`; elsewhere the gate must stay shut.
#![cfg(all(feature = "large-region", feature = "internals"))]

use sefer_alloc::alloc_core::dense_large_gate::DenseLargeGate;
use sefer_alloc::alloc_core::dense_large_route::DenseLargeRoute;

const KIB: usize = 1 << 10;
const MIB: usize = 1 << 20;

/// A gate opened by two dense blocks.
fn open_gate() -> DenseLargeGate {
    let mut gate = DenseLargeGate::new();
    gate.set_eligible(true);
    gate.sample(true);
    assert_eq!(gate.route(MIB), DenseLargeRoute::Old);
    assert!(!gate.take_opened());
    gate.sample(true);
    gate
}

fn until_due(gate: &mut DenseLargeGate) {
    for _ in 0..gate.period() {
        gate.note_large_alloc();
    }
}

/// Rejects: a closed gate that routes to regions, and an opening reported
/// never or twice.
#[test]
fn opening_takes_two_dense_blocks_and_is_reported_once() {
    let mut gate = open_gate();
    assert_eq!(gate.route(MIB), DenseLargeRoute::Region);
    assert!(gate.take_opened());
    assert!(!gate.take_opened() && !gate.take_closed());
}

/// Rejects: a check that takes any size at once, one that never takes a block
/// above 1 MiB, one that takes a block the sampler cannot judge, and one that
/// stays due after its fresh mapping.
#[test]
fn a_due_check_takes_a_small_block_or_a_patient_one() {
    let mut gate = open_gate();
    until_due(&mut gate);
    for _ in 0..64 {
        assert_eq!(gate.route(2 * MIB), DenseLargeRoute::Region);
    }
    assert_eq!(gate.route(16 * MIB), DenseLargeRoute::Region);
    assert_eq!(gate.route(2 * MIB), DenseLargeRoute::Check);
    assert_eq!(gate.route(MIB), DenseLargeRoute::Check);
    assert!(!gate.fresh_mapping(true, true), "the check is unadvised");
    assert_eq!(gate.route(512 * KIB), DenseLargeRoute::Region);
    until_due(&mut gate);
    assert_eq!(gate.route(2 * MIB), DenseLargeRoute::Region);
    assert_eq!(gate.route(MIB), DenseLargeRoute::Check);
    gate.postpone_check();
    assert_eq!(gate.route(MIB), DenseLargeRoute::Region);
}

/// Rejects: a close that is not reported, and a new owner that starts open or
/// is told about the previous owner's changes.
#[test]
fn a_close_is_reported_and_a_new_owner_starts_quiet() {
    let mut gate = open_gate();
    assert!(gate.take_opened());
    for _ in 0..5 {
        gate.sample(false);
    }
    assert_eq!(gate.route(MIB), DenseLargeRoute::Old);
    assert!(gate.take_closed());
    assert!(!gate.take_closed());
    let mut gate = open_gate();
    gate.reset();
    assert_eq!(gate.route(MIB), DenseLargeRoute::Old);
    assert!(!gate.take_opened() && !gate.take_closed());
}

#[cfg(all(
    feature = "alloc-global",
    feature = "bench-internals",
    not(feature = "hardened"),
    not(feature = "numa-aware"),
    target_os = "linux",
    target_pointer_width = "64",
    not(miri)
))]
mod heap {
    use super::{KIB, MIB};
    use core::alloc::Layout;
    use std::sync::{Mutex, MutexGuard};

    use sefer_alloc::alloc_core::policy::large_thp_runtime::PeakRetentionBudget as Budget;
    use sefer_alloc::{AllocCore, CachedPayloadDecommit};

    /// Below today's advice minimum, so its residency is judged.
    const DENSE: usize = 2 * MIB + 512 * KIB;
    /// The smallest Large block used here. A check takes it at once, but not
    /// under `medium-classes`, where up to 1 MiB is served by size classes.
    const SMALL: usize = if cfg!(feature = "medium-classes") {
        MIB + 64 * KIB
    } else {
        512 * KIB
    };

    static SERIAL: Mutex<()> = Mutex::new(());

    fn serial() -> MutexGuard<'static, ()> {
        SERIAL.lock().unwrap_or_else(|p| p.into_inner())
    }

    fn host_madvises() -> bool {
        let on = std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled")
            .is_ok_and(|s| s.contains("[madvise]"));
        assert!(
            on || std::env::var_os("SEFER_REQUIRE_THP_MADVISE").is_none(),
            "the host must run THP `madvise`"
        );
        on
    }

    /// The default config: `Auto`.
    fn core() -> AllocCore {
        let mut core = AllocCore::new(CachedPayloadDecommit::Keep).expect("primordial");
        // No decay step: the tests watch the gate alone.
        core.dbg_set_decay_config(1000, 3_600_000, 256 * MIB);
        core
    }

    fn layout(size: usize) -> Layout {
        Layout::from_size_align(size, 16).unwrap()
    }

    fn alloc(core: &mut AllocCore, size: usize) -> *mut u8 {
        let p = core.alloc(layout(size));
        assert!(!p.is_null());
        p
    }

    fn free(core: &mut AllocCore, p: *mut u8, size: usize) {
        // SAFETY: a block of this core with this size.
        unsafe { core.dealloc(p, layout(size)) };
    }

    fn dense(core: &mut AllocCore) -> *mut u8 {
        let p = alloc(core, DENSE);
        // SAFETY: inside the live block.
        unsafe { p.write_bytes(1, DENSE) };
        p
    }

    /// Two dense blocks, kept live; the next eligible call is a region run.
    fn open(core: &mut AllocCore) -> [*mut u8; 2] {
        [dense(core), dense(core)]
    }

    /// Rejects: a gate ignored by `Auto`, and a Large cache lost by a program
    /// that never writes densely.
    #[test]
    fn sparse_blocks_never_create_a_region() {
        let _serial = serial();
        let mut core = core();
        for _ in 0..200 {
            let p = alloc(&mut core, DENSE);
            free(&mut core, p, DENSE);
        }
        let stats = core.dbg_large_region();
        assert_eq!((stats.regions_created, stats.runs_carved), (0, 0));
        assert!(!stats.gate.open);
        assert_ne!(core.dbg_large_cache_used(), 0, "the span stayed cached");
    }

    /// Rejects: a slow opening, spans a region replaces left in the Large
    /// cache, and old blocks that a later free caches again.
    #[test]
    fn two_dense_blocks_open_it_and_the_cache_gives_up_replaced_spans() {
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        let mut core = core();
        let spare = alloc(&mut core, 8 * MIB + MIB);
        free(&mut core, spare, 9 * MIB);
        assert_ne!(core.dbg_large_cache_used(), 0);
        let old = open(&mut core);
        let run = alloc(&mut core, SMALL);
        let stats = core.dbg_large_region();
        assert!(stats.gate.open, "{stats:?}");
        assert_eq!(stats.runs_carved, 1);
        assert_eq!(core.dbg_large_cache_used(), 0);
        for p in old {
            free(&mut core, p, DENSE);
        }
        assert_eq!(core.dbg_large_cache_used(), 0);
        free(&mut core, run, SMALL);
    }

    /// Rejects: an opening gate that empties the whole Large cache inside one
    /// call, and one that stops after the first slice.
    #[test]
    fn an_opening_gate_flushes_a_large_cache_in_slices() {
        /// Too large to be judged; each takes a 12 MiB span, six take 72 MiB.
        const SPARE: usize = 9 * MIB;
        const SPAN: usize = 12 * MIB;
        const SLICE: usize = 16 * MIB;
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        let mut core = core();
        let spare: Vec<_> = (0..6).map(|_| alloc(&mut core, SPARE)).collect();
        for p in spare {
            free(&mut core, p, SPARE);
        }
        let old = open(&mut core);
        let cached = core.dbg_large_cache_used();
        assert_eq!(cached, 6 * SPAN, "precondition");
        assert!(core.dbg_large_region().in_force.max_block_bytes() >= SPAN);
        let mut left = cached;
        let mut calls = 0;
        while left != 0 {
            let p = alloc(&mut core, SMALL);
            let now = core.dbg_large_cache_used();
            // Whole spans: at most one span past the slice.
            assert!(
                left - now < SLICE + SPAN,
                "one call released {}",
                left - now
            );
            assert!(now < left, "the flush stopped at {now}");
            free(&mut core, p, SMALL);
            left = now;
            calls += 1;
        }
        assert!(calls >= 3, "{calls}");
        for p in old {
            free(&mut core, p, DENSE);
        }
    }

    /// Rejects: a region block counted as live by its allocation, by the count
    /// made anew, or taken off by its free. The cache never holds such a block.
    #[cfg(feature = "large-cache-adaptive")]
    #[test]
    fn a_region_block_is_not_counted_as_live() {
        /// Too large to be judged.
        const SPARE: usize = 9 * MIB;
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        let mut core = core();
        // The ninth cached span creates the state that counts.
        let spare: Vec<_> = (0..9).map(|_| alloc(&mut core, SPARE)).collect();
        for p in spare {
            free(&mut core, p, SPARE);
        }
        let live = |core: &AllocCore| core.dbg_large_cache_adaptive().expect("sidecar").1;
        assert_eq!(live(&core), 0);
        let old = open(&mut core);
        let ordinary: usize = old.iter().map(|&p| core.dbg_span_usable_of(p)).sum();
        assert_eq!(live(&core), ordinary);

        let run = alloc(&mut core, SMALL);
        assert_eq!(core.dbg_large_region().runs_carved, 1);
        assert_eq!(live(&core), ordinary, "allocation");
        core.dbg_set_large_cache_adaptive(false);
        core.dbg_set_large_cache_adaptive(true);
        assert_eq!(live(&core), ordinary, "counted anew");
        free(&mut core, run, SMALL);
        assert_eq!(live(&core), ordinary, "free");
        for p in old {
            free(&mut core, p, DENSE);
        }
        assert_eq!(live(&core), 0);
    }

    /// Rejects: checks that wait behind cache hits or regions, a closed gate
    /// that keeps idle memory or new runs, and live runs lost by the close.
    #[test]
    fn sparse_checks_close_it_and_nothing_stays_idle() {
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        let mut core = core();
        let old = open(&mut core);
        let live = alloc(&mut core, SMALL);
        // SAFETY: a live block.
        unsafe { live.write_bytes(7, SMALL) };
        let idle = alloc(&mut core, 4 * MIB);
        free(&mut core, idle, 4 * MIB);
        assert_ne!(core.dbg_large_region().idle_bytes, 0);
        // Untouched blocks: every check is sparse.
        let mut calls = 0;
        while core.dbg_large_region().gate.open {
            let p = alloc(&mut core, SMALL);
            free(&mut core, p, SMALL);
            calls += 1;
            assert!(calls < 2000, "{:?}", core.dbg_large_region());
        }
        let p = alloc(&mut core, SMALL);
        let closed = core.dbg_large_region();
        assert!(closed.gate.checks >= 5, "{closed:?}");
        assert_eq!(closed.idle_bytes, 0, "{closed:?}");
        assert_eq!(closed.share_bytes, 0);
        free(&mut core, p, SMALL);
        // SAFETY: still live.
        assert!(unsafe { core::slice::from_raw_parts(live, SMALL) }
            .iter()
            .all(|&b| b == 7));
        free(&mut core, live, SMALL);
        assert_eq!(core.dbg_large_region().idle_bytes, 0);
        for p in old {
            free(&mut core, p, DENSE);
        }
    }

    /// Growth-room realloc keeps Large-to-Large moves behind Auto's gate.
    #[cfg(all(
        feature = "large-realloc-growth-room",
        not(feature = "large-reserved-capacity"),
        not(feature = "medium-classes")
    ))]
    #[test]
    fn growth_room_large_realloc_respects_region_gate() {
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        const GROWN: usize = 5 * MIB;
        const FINAL: usize = 9 * MIB;

        // Two dense Large allocations open the gate; growing the second one
        // is an actual Large-to-Large move into a region run.
        let mut open_core = core();
        let old = open(&mut open_core);
        let source = old[1];
        // SAFETY: source is a live DENSE allocation and realloc consumes it.
        let region = unsafe { open_core.realloc(source, layout(DENSE), GROWN) };
        assert!(!region.is_null(), "open-gate Large realloc must succeed");
        assert!(open_core.dbg_large_region().gate.open);
        assert_eq!(open_core.dbg_large_region().runs_carved, 1);
        // SAFETY: `region` is live for `DENSE` bytes after the realloc.
        assert!(unsafe { core::slice::from_raw_parts(region, DENSE) }
            .iter()
            .all(|&byte| byte == 1));
        free(&mut open_core, region, GROWN);
        free(&mut open_core, old[0], DENSE);

        // Cold gate: identical Large sizes take the ordinary reservation. The
        // seed stays sparse: with the copy it would be the second dense block.
        // The growth-room capacity must still support a later in-place grow.
        let mut closed_core = core();
        let seed = alloc(&mut closed_core, DENSE);
        // SAFETY: both ends of the live source payload.
        unsafe {
            seed.write_bytes(2, 4 * KIB);
            seed.add(DENSE - 4 * KIB).write_bytes(3, 4 * KIB);
        }
        // SAFETY: live DENSE allocation, consumed by this Large-to-Large grow.
        let ordinary = unsafe { closed_core.realloc(seed, layout(DENSE), GROWN) };
        assert!(
            !ordinary.is_null(),
            "closed-gate Large realloc must succeed"
        );
        assert!(!closed_core.dbg_large_region().gate.open);
        assert_eq!(closed_core.dbg_large_region().runs_carved, 0);
        let span = closed_core.dbg_span_usable_of(ordinary);
        let capacity = closed_core.dbg_reserved_capacity_of(ordinary);
        assert!(
            capacity > span,
            "growth-room reservation must exceed committed span"
        );
        // SAFETY: `ordinary` is live for `DENSE` bytes after the realloc.
        let copied = unsafe { core::slice::from_raw_parts(ordinary, DENSE) };
        assert!(copied[..4 * KIB].iter().all(|&byte| byte == 2));
        assert!(copied[DENSE - 4 * KIB..].iter().all(|&byte| byte == 3));
        // SAFETY: in-place growth consumes the current GROWN allocation.
        let extended = unsafe { closed_core.realloc(ordinary, layout(GROWN), FINAL) };
        assert_eq!(
            extended, ordinary,
            "reserved growth room must serve the next grow"
        );
        assert!(closed_core.dbg_span_usable_of(extended) >= FINAL);
        free(&mut closed_core, extended, FINAL);
    }

    /// Rejects: a close that purges all idle memory inside one call, and one
    /// that leaves a part of it for ever.
    #[test]
    fn a_close_returns_idle_memory_in_slices() {
        const RUN: usize = 8 * MIB - 8 * KIB;
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        let mut core = core();
        let old = open(&mut core);
        let runs: Vec<_> = (0..12).map(|_| alloc(&mut core, RUN)).collect();
        for p in runs {
            free(&mut core, p, RUN);
        }
        let before = core.dbg_large_region();
        assert!(before.idle_bytes >= 80 * MIB, "{before:?}");
        let (mut calls, mut idle, mut largest) = (0, before.idle_bytes, 0);
        while core.dbg_large_region().gate.open || idle != 0 {
            let p = alloc(&mut core, SMALL);
            let now = core.dbg_large_region().idle_bytes;
            largest = largest.max(idle.saturating_sub(now));
            free(&mut core, p, SMALL);
            idle = core.dbg_large_region().idle_bytes;
            calls += 1;
            assert!(calls < 2000, "{:?}", core.dbg_large_region());
        }
        assert!((16 * MIB..=18 * MIB).contains(&largest), "{largest}");
        assert_eq!(core.dbg_large_region().share_bytes, 0);
        for p in old {
            free(&mut core, p, DENSE);
        }
    }

    /// Rejects: a refused share ignored, so that `Auto` keeps carving runs it
    /// can only purge.
    #[test]
    fn a_refused_share_stops_new_region_blocks() {
        let _serial = serial();
        if !host_madvises() {
            return;
        }
        assert!(Budget::try_take(Budget::BYTES, Budget::BYTES));
        let mut core = core();
        let old = open(&mut core);
        let blocks: Vec<_> = (0..40).map(|_| alloc(&mut core, 8 * MIB - 8192)).collect();
        for p in blocks {
            free(&mut core, p, 8 * MIB - 8192);
        }
        let refused = core.dbg_large_region();
        assert!(
            refused.share_refused > 0 && refused.share_blocked,
            "{refused:?}"
        );
        let p = alloc(&mut core, SMALL);
        assert_eq!(core.dbg_large_region().runs_carved, refused.runs_carved);
        free(&mut core, p, SMALL);
        for p in old {
            free(&mut core, p, DENSE);
        }
        drop(core);
        Budget::give_back(Budget::BYTES);
        assert_eq!(Budget::used(), 0);
    }
}
