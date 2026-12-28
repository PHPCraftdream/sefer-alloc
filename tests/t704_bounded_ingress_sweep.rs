//! Task #704: opt-in `bounded-ingress-sweep` integration tests.
//!
//! Every test is ISOLATED IN ITS OWN CHILD PROCESS: it self-spawns the test
//! binary (`current_exe` via `support/child_process.rs`, `--exact <name>
//! --nocapture`) with `SEFER_T704_CHILD=1` and runs its scenario body only
//! in that child. The parent asserts the child's exit success AND the
//! non-vacuous success marker `T704_SCENARIO_OK=<name>`, printed only after
//! every scenario assert passed. The env flag makes recursion impossible.
//! Each scenario gets fresh process-wide allocator state — no shared heap —
//! and the workload `SeferAlloc` static is driven directly (NOT installed as
//! the process allocator): all non-workload traffic goes through `System`.
//!
//! Fixture: fill the target class until the heap crosses N DISTINCT segment
//! bases (by global list membership — a refill batch may revisit an earlier
//! base), pick targets by a single linear scan in fill order — never by
//! comparing virtual addresses. A `ClassTracker` records every class code
//! the fixture consumes: fresh-class preconditions are VERIFIED against it,
//! and all probe/decoy classes are asserted pairwise disjoint up front.
//!
//! 1. **One notified segment per Small allocation, no trim**: four targets
//!    freed remotely (one pending record + notification per segment); ONE
//!    allocating call for an unrelated class (256 B, the T703 decoy class)
//!    sweeps EXACTLY ONE notified slot and spends the budget on the miss
//!    (`dbg_ingress_sweep_counters` delta == `(slots: 1, hits: 0)`); three
//!    probes on tracked-fresh classes sweep one slot each; a fifth fresh
//!    sentinel sweeps ZERO. Reuse proven by re-issuing all target addresses.
//! 2. **Reservation-refuser OOM rescue, pending target BEHIND an unrelated
//!    notification**: 8192 B decoy first (lower table slot; disjoint from
//!    the scenario-1 probes), 1024 fill across 5 bases BEFORE the refuser is
//!    armed, then exhausted under `dbg_refuse_next_reserves(u32::MAX)`.
//!    Decoy + target freed remotely; the still-armed refusal makes ONE
//!    ordinary `alloc(1024)` sweep the decoy slot (MISS, budget spent) and
//!    run the production forced rescue, which drains the target's record and
//!    returns the TARGET's block (`rescue_oom_avoided` delta is
//!    `alloc-stats`-gated: the STANDALONE row runs without that feature).
//! 3. **Injected leaf-spill failure on the same fixture**: identical fixture
//!    (decoy class 4096 B, disjoint from every other fixture class), refuser
//!    DISARMED for the recovery call, `SmallSidecar::fail_next_spills_for_test(1)`
//!    armed instead (per `b4_r3_batch_issue_leaf_boundary.rs`; skipped under
//!    `class-run-records`, which changes first-run leaf bookkeeping). The
//!    fixture class is 512 B: only classes with block size < 1024 promote
//!    and spill leaves (`TILE_MODE_MIN_BYTES` in `leaf_classes.rs` — tile-mode
//!    classes like 1024 B bypass leaf promotion entirely). The class is
//!    EXHAUSTED under the refusal before disarming, so the recovery call's
//!    next carve crosses into a VIRGIN leaf and hits the injector. The SAME
//!    FIRST call must still return the TARGET's useful address, sweep exactly
//!    one slot (MISS), and leave the injector CONSUMED.
//! 4. **Retry-only graceful null**: the EXACT same flow as scenario 3 (decoy
//!    8192 B, 512 B fixture), but the single public call requests a
//!    NEVER-BEFORE-ALLOCATED fresh leaf class (256 B), NOT 512. The injected
//!    spill on the fresh carve must surface as a graceful NULL with the
//!    injector CONSUMED and at least ONE swept slot (the decoy, MISS) — the
//!    post-failure retry scan is EXEMPT from the ordinary sweep count and may
//!    drain both remaining records. All classes disjoint.
//!
//! CI matrix rows (unchanged): STANDALONE `bounded-ingress-sweep internals
//! bench-internals` (implies `alloc-global`, `alloc-xthread`,
//! `alloc-segment-directory`; NOT `production`, NOT `alloc-stats`), plus
//! `production bounded-ingress-sweep internals bench-internals alloc-stats`
//! with and without `hardened`. Run (CI-only; no local cargo):
//!   cargo test --features "bounded-ingress-sweep internals bench-internals" \
//!     --test t704_bounded_ingress_sweep
#![cfg(all(
    feature = "alloc-global",
    feature = "alloc-xthread",
    feature = "alloc-segment-directory",
    feature = "bounded-ingress-sweep",
    feature = "bench-internals",
    feature = "internals",
    not(feature = "numa-aware"),
    not(miri)
))]

#[path = "support/child_process.rs"]
mod child_process;

use std::alloc::{GlobalAlloc, Layout};
use std::thread;

use sefer_alloc::alloc_core::{AllocCore, SegmentLayout};
use sefer_alloc::registry::segment_route::SmallSidecar;
use sefer_alloc::{CachedPayloadDecommit, SeferAlloc};

/// Driven directly (NOT installed as the process allocator): workload
/// allocations run through it, everything else through `System`.
static GLOBAL: SeferAlloc = SeferAlloc::new(CachedPayloadDecommit::Keep);

/// Set only on the self-spawned child; makes recursion impossible.
const CHILD: &str = "SEFER_T704_CHILD";
/// Printed by the child ONLY after every scenario assert passed.
const OK_PREFIX: &str = "T704_SCENARIO_OK=";

/// The remotely freed Small class (a T703 wave size).
const TARGET_SIZE: usize = 1024;
/// The unrelated probe class (the T703 decoy size — absent from the wave).
const PROBE_SIZE: usize = 256;
/// Exact leaf class (block size 512 < `TILE_MODE_MIN_BYTES` = 1024) of the
/// spill-injection fixtures: tile-mode classes (block size >= 1024, e.g. the
/// 1024 B reservation fixture) bypass leaf promotion, so their carves can
/// NEVER hit the spill injector.
const LEAF_TARGET_SIZE: usize = 512;
/// The tracked-fresh probe classes consumed after the first probe.
const FRESH_PROBE_SIZES: [usize; 3] = [128, 512, 2048];
/// The sentinel probe class: a FIFTH tracked-fresh class whose allocating
/// call must find the ingress cell EMPTY.
const SENTINEL_PROBE_SIZE: usize = 6144;
/// Distinct segments test 1 crosses before it stops filling (the last holds
/// at least two live blocks so it can never empty out and be released).
const SEGMENTS: usize = 4;
/// Distinct bases the rescue fixture crosses BEFORE the refuser is armed.
const ARMED_BASES: usize = 5;
/// Decoy of the refusal-rescue fixture: allocated BEFORE the fill so its
/// segment registers at a LOWER table slot than every fixture segment;
/// disjoint from every scenario-1 probe class.
const DECOY_SIZE: usize = 8192;
/// Decoy of the spill-recovery fixture, disjoint from every other class.
const DECOY_LEAF_SIZE: usize = 4096;
/// Fresh exact leaf class (256 B) requested by the retry-only scenario
/// (NEVER allocated in its child process before the single failing call).
const RETRY_SIZE: usize = 256;

fn target_layout() -> Layout {
    Layout::from_size_align(TARGET_SIZE, 16).unwrap()
}

fn probe_layout(size: usize) -> Layout {
    Layout::from_size_align(size, 16).unwrap()
}

/// Runs `body` isolated in a fresh child process. In the child (env flag
/// set) the body runs and the success marker is printed only afterwards; in
/// the parent the child is spawned `--exact`, and BOTH its exit success and
/// the marker are asserted — no recursion, no vacuous pass.
fn run_isolated(name: &'static str, body: impl FnOnce()) {
    if std::env::var(CHILD).as_deref() == Ok("1") {
        body();
        println!("{OK_PREFIX}{name}");
        return;
    }
    let out = child_process::child_process()
        .args(["--exact", name, "--nocapture", "--test-threads=1"])
        .env(CHILD, "1")
        .output()
        .expect("t704 self-spawn");
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(
        out.status.success(),
        "{name}: child failed ({})\nstdout:\n{stdout}\nstderr:\n{}",
        out.status,
        String::from_utf8_lossy(&out.stderr)
    );
    assert!(
        stdout.contains(&format!("{OK_PREFIX}{name}")),
        "{name}: the non-vacuous success marker is missing — the child did \
         NOT complete the scenario\n{stdout}"
    );
}

/// Asserts every size resolves to a Small class and all classes are PAIRWISE
/// DISTINCT.
fn assert_disjoint_small_classes(sizes: &[usize]) {
    let mut codes: Vec<usize> = Vec::with_capacity(sizes.len());
    for &size in sizes {
        let class = SegmentLayout::class_for(size, 16)
            .unwrap_or_else(|| panic!("{size} B must resolve to a small class"));
        assert!(
            !codes.contains(&class),
            "class {class} of the {size} B probe/decoy is NOT disjoint from \
             the other fixture classes"
        );
        codes.push(class);
    }
}

/// Fixture class tracking: every class code the fixture has consumed in this
/// process. Fresh-class preconditions are verified against this set.
#[derive(Default)]
struct ClassTracker {
    used: Vec<usize>,
}

impl ClassTracker {
    fn class_of(size: usize) -> usize {
        SegmentLayout::class_for(size, 16)
            .unwrap_or_else(|| panic!("{size} B must resolve to a small class"))
    }
    fn record(&mut self, size: usize) {
        let class = Self::class_of(size);
        if !self.used.contains(&class) {
            self.used.push(class);
        }
    }
    fn assert_fresh(&self, size: usize) {
        let class = Self::class_of(size);
        assert!(
            !self.used.contains(&class),
            "the {size} B class must be FRESH: never used by the fixture so \
             far, or its discovery fast path could skip the ingress sweep"
        );
    }
}

/// Reset-on-drop guard for the process-wide reservation refuser.
struct RefusalGuard;

impl Drop for RefusalGuard {
    fn drop(&mut self) {
        AllocCore::dbg_refuse_next_reserves(0);
    }
}

/// Fills `size` blocks until the heap crosses `bases_wanted` DISTINCT
/// segment bases — by GLOBAL list membership, never by comparing consecutive
/// blocks. Returns `(blocks, bases)`.
fn fill_segments(
    bases_wanted: usize,
    size: usize,
    mut core_alloc: impl FnMut(Layout) -> *mut u8,
) -> (Vec<*mut u8>, Vec<usize>) {
    let layout = probe_layout(size);
    let mut blocks: Vec<*mut u8> = Vec::new();
    let mut bases: Vec<usize> = Vec::new();
    let mut blocks_in_newest = 0usize;
    // Size-aware cap: the last segment keeps >= 2 live blocks.
    let cap = (bases_wanted + 2) * (SegmentLayout::SEGMENT / size);
    for _ in 0..cap {
        let p = core_alloc(layout);
        assert!(!p.is_null(), "fixture fill alloc OOM");
        let base = SegmentLayout::segment_base_of(p as usize);
        if !bases.contains(&base) {
            bases.push(base);
            blocks_in_newest = 0;
        }
        if base == bases[bases.len() - 1] {
            blocks_in_newest += 1;
        }
        blocks.push(p);
        if bases.len() >= bases_wanted && blocks_in_newest >= 2 {
            break;
        }
    }
    assert_eq!(
        bases.len(),
        bases_wanted,
        "fixture fill could not cross {bases_wanted} distinct segments within {cap} blocks"
    );
    (blocks, bases)
}

/// ONE target per distinct segment (the FIRST block issued in that segment —
/// deterministic in fill order), every other block stays live as an anchor.
fn pick_targets(blocks: &[*mut u8], bases: &[usize]) -> Vec<*mut u8> {
    let mut targets: Vec<*mut u8> = Vec::with_capacity(bases.len());
    for &base in bases {
        let p = blocks
            .iter()
            .copied()
            .find(|&p| SegmentLayout::segment_base_of(p as usize) == base)
            .expect("each chosen segment holds at least one issued block");
        targets.push(p);
    }
    targets
}

// ── Test 1: one notified segment per Small allocation; all four records
//    consumed and reused by ordinary allocations alone, WITHOUT any trim ────

#[test]
fn one_alloc_sweeps_one_notified_segment_and_accounts_exactly() {
    run_isolated(
        "one_alloc_sweeps_one_notified_segment_and_accounts_exactly",
        || {
            assert_disjoint_small_classes(&[
                TARGET_SIZE,
                PROBE_SIZE,
                128,
                512,
                2048,
                SENTINEL_PROBE_SIZE,
            ]);

            // The OWNER must be a fresh thread: first allocation binds a registry
            // slot, whose heap is routed and whose ingress cell is armed.
            let handle = thread::spawn(|| {
                let mut tracker = ClassTracker::default();
                let layout = target_layout();

                // Fixture: cross SEGMENTS full segments by linear scan, 1 target
                // each, anchors live.
                tracker.record(TARGET_SIZE);
                let (blocks, bases) =
                    fill_segments(SEGMENTS, TARGET_SIZE, |l| unsafe { GLOBAL.alloc(l) });
                let targets = pick_targets(&blocks, &bases[..SEGMENTS]);
                assert_eq!(targets.len(), SEGMENTS);
                let target_addrs: Vec<usize> = targets.iter().map(|&p| p as usize).collect();

                // Remote free wave: one pending record + notification per segment.
                // `System` serves the freer's own traffic, so the wave is the ONLY
                // source of records.
                let addrs = target_addrs.clone();
                let freer = thread::spawn(move || {
                    for addr in addrs {
                        // SAFETY: address + provenance round-trip of the target
                        // allocated on the owner thread with `layout`; freed
                        // exactly once.
                        let ptr: *mut u8 = core::ptr::with_exposed_provenance_mut(addr);
                        // SAFETY: remote free of the live issued block above.
                        unsafe { GLOBAL.dealloc(ptr, layout) };
                    }
                });
                freer.join().unwrap();

                // THE CONTRACT: ONE allocating call for an UNRELATED class sweeps
                // EXACTLY ONE notified slot and spends the budget on the miss.
                let (slots0, hits0) = GLOBAL.dbg_ingress_sweep_counters();
                tracker.assert_fresh(PROBE_SIZE);
                // SAFETY: nonzero layout; freed during cleanup below.
                let first_probe = unsafe { GLOBAL.alloc(probe_layout(PROBE_SIZE)) };
                assert!(!first_probe.is_null(), "unrelated-class probe alloc OOM");
                tracker.record(PROBE_SIZE);
                let (slots1, hits1) = GLOBAL.dbg_ingress_sweep_counters();
                assert_eq!(
                    slots1 - slots0,
                    1,
                    "one Small allocation must sweep EXACTLY ONE notified segment \
                 (slots {slots0} -> {slots1})"
                );
                assert_eq!(
                    hits1 - hits0,
                    0,
                    "the probe class is absent from every notified segment: the one \
                 drained slot must be a MISS (hits {hits0} -> {hits1})"
                );
                let mut probes: Vec<(*mut u8, Layout)> =
                    vec![(first_probe, probe_layout(PROBE_SIZE))];

                // Without ANY trim: three more allocating calls, each on a
                // tracked-fresh class, each ALSO sweeping EXACTLY ONE slot.
                for &size in &FRESH_PROBE_SIZES {
                    tracker.assert_fresh(size);
                    let probe_layout = probe_layout(size);
                    let (slots_a, hits_a) = GLOBAL.dbg_ingress_sweep_counters();
                    // SAFETY: nonzero layout; freed during cleanup below.
                    let probe = unsafe { GLOBAL.alloc(probe_layout) };
                    assert!(!probe.is_null(), "fresh-class probe alloc OOM");
                    tracker.record(size);
                    let (slots_b, hits_b) = GLOBAL.dbg_ingress_sweep_counters();
                    assert_eq!(
                        slots_b - slots_a,
                        1,
                        "EVERY allocating call sweeps EXACTLY ONE notified segment \
                     while any record is still pending (slots {slots_a} -> \
                     {slots_b} for the fresh {size} B class)"
                    );
                    assert_eq!(
                        hits_b - hits_a,
                        0,
                        "the fresh {size} B class is absent from every notified \
                     segment: its sweep must be a MISS (hits {hits_a} -> {hits_b})"
                    );
                    probes.push((probe, probe_layout));
                }

                // Sentinel: a FIFTH tracked-fresh class must find the cell EMPTY.
                tracker.assert_fresh(SENTINEL_PROBE_SIZE);
                let sentinel_layout = probe_layout(SENTINEL_PROBE_SIZE);
                let (slots_a, hits_a) = GLOBAL.dbg_ingress_sweep_counters();
                // SAFETY: nonzero layout; freed during cleanup below.
                let sentinel = unsafe { GLOBAL.alloc(sentinel_layout) };
                assert!(!sentinel.is_null(), "sentinel probe alloc OOM");
                let (slots_b, hits_b) = GLOBAL.dbg_ingress_sweep_counters();
                assert_eq!(
                    slots_b - slots_a,
                    0,
                    "all {} records were consumed WITHOUT any trim (slots {slots_a} \
                 -> {slots_b})",
                    SEGMENTS
                );
                assert_eq!(hits_b - hits_a, 0);
                probes.push((sentinel, sentinel_layout));

                // Reuse: all four target addresses come back through the drained
                // free lists; every issued block is freed exactly once in cleanup.
                let mut reissued: Vec<usize> = Vec::new();
                for _ in 0..blocks.len() {
                    // SAFETY: nonzero layout; freed exactly once below.
                    let p = unsafe { GLOBAL.alloc(layout) };
                    assert!(!p.is_null(), "reuse re-issue alloc OOM");
                    reissued.push(p as usize);
                    if target_addrs.iter().all(|t| reissued.contains(t)) {
                        break;
                    }
                }
                for &t in &target_addrs {
                    assert!(
                        reissued.contains(&t),
                        "target address {t:#x} was not re-issued by the drained \
                     segments — its free was lost"
                    );
                }

                // Cleanup: everything issued on this thread, freed exactly once.
                // The four targets were OWNERSHIP-TRANSFERRED by the remote frees,
                // then re-issued (live again); freed through `reissued` only.
                // SAFETY: every pointer is a live allocation issued above.
                unsafe {
                    for &(p, l) in &probes {
                        GLOBAL.dealloc(p, l);
                    }
                    for &p in &blocks {
                        if !targets.contains(&p) {
                            GLOBAL.dealloc(p, layout);
                        }
                    }
                    for &addr in &reissued {
                        GLOBAL.dealloc(addr as *mut u8, layout);
                    }
                }
            });
            handle.join().unwrap();
        },
    );
}

// ── Tests 2, 3 and 4: shared rescue fixture. `keep_refusal` selects the OOM
//    face: armed refuser (test 2) vs DISARMED refuser with one injected
//    leaf-spill failure (test 3). `retry_only` runs the EXACT same flow —
//    including freeing the decoy AND the `target_size` target — but the
//    single public call requests the fresh NEVER-allocated `RETRY_SIZE`
//    class and must return NULL on the injected spill (test 4). ─────────────

/// The shared fixture. `target_size` is the class filled, exhausted under
/// the refusal, freed remotely and requested by the recovery call. The FIRST
/// (and only) ordinary allocating call after the remote free sweeps exactly
/// one notified slot — the decoy, a MISS. Sweep-count assertions cover that
/// ordinary attempt only; any retry scan after a refusal or a rescue is
/// exempt. `keep_refusal == true` keeps `dbg_refuse_next_reserves` armed
/// through the call (production OOM rescue serving the target); `false`
/// disarms it and arms `fail_next_spills_for_test` instead (`fastbin ? 2 : 1`
/// under `retry_only`, else 1). `retry_only` requests the fresh
/// never-allocated `RETRY_SIZE` and asserts a graceful NULL with the
/// injector consumed; any other mode asserts the TARGET's useful address.
fn run_rescue_scenario(
    decoy_size: usize,
    target_size: usize,
    keep_refusal: bool,
    retry_only: bool,
) {
    assert_disjoint_small_classes(&[decoy_size, target_size, RETRY_SIZE]);

    // Fresh owner thread: first allocation binds a registry slot, whose heap
    // is routed and whose ingress cell is armed.
    let handle = thread::spawn(move || {
        let mut tracker = ClassTracker::default();
        let layout = probe_layout(target_size);
        let decoy_layout = probe_layout(decoy_size);

        tracker.assert_fresh(decoy_size);
        // SAFETY: nonzero layout; ownership is transferred by the remote free
        // below (never freed on this thread again).
        let decoy = unsafe { GLOBAL.alloc(decoy_layout) };
        assert!(!decoy.is_null(), "decoy alloc OOM");
        tracker.record(decoy_size);
        let decoy_base = SegmentLayout::segment_base_of(decoy as usize);

        // Fill FIRST (5 distinct bases, everything live), only then arm the
        // refuser and exhaust the class: with every reservation refused, no
        // bump or magazine capacity of the class can remain.
        tracker.assert_fresh(target_size);
        let (mut blocks, bases) =
            fill_segments(ARMED_BASES, target_size, |l| unsafe { GLOBAL.alloc(l) });
        tracker.record(target_size);
        let target = pick_targets(&blocks, &bases[ARMED_BASES - 1..]).remove(0);
        let target_base = SegmentLayout::segment_base_of(target as usize);
        assert_ne!(
            decoy_base, target_base,
            "the decoy's segment must register BEFORE the target's (lower table \
             slot)"
        );

        AllocCore::dbg_refuse_next_reserves(u32::MAX);
        let refusal = RefusalGuard;
        // Size-aware cap for the exhaustion loop.
        let cap = (ARMED_BASES + 2) * (SegmentLayout::SEGMENT / target_size);
        let mut exhausted = false;
        for _ in 0..cap {
            // SAFETY: nonzero layout; freed during cleanup below.
            let p = unsafe { GLOBAL.alloc(layout) };
            if p.is_null() {
                exhausted = true;
                break;
            }
            blocks.push(p);
        }
        assert!(
            exhausted,
            "the armed refusal must exhaust the {target_size} B class within {cap} \
             blocks — the recovery call's next carve must cross into a VIRGIN \
             leaf"
        );
        if !keep_refusal {
            drop(refusal);
            SmallSidecar::fail_next_spills_for_test(if retry_only {
                if cfg!(feature = "fastbin") {
                    2
                } else {
                    1
                }
            } else {
                1
            });
        }

        // Remote free wave: decoy + target (distinct bases, checked above),
        // one record + notification each, the decoy's strictly AHEAD in the
        // ascending slot walk. `System` serves the freer's own traffic.
        let decoy_addr = decoy as usize;
        let target_addr = target as usize;
        let freer_layout = layout;
        let freer = thread::spawn(move || {
            // SAFETY: address + provenance round-trips of the live blocks
            // allocated on the owner thread; each freed exactly once.
            let ptr: *mut u8 = core::ptr::with_exposed_provenance_mut(decoy_addr);
            unsafe { GLOBAL.dealloc(ptr, decoy_layout) };
            let ptr: *mut u8 = core::ptr::with_exposed_provenance_mut(target_addr);
            unsafe { GLOBAL.dealloc(ptr, freer_layout) };
        });
        freer.join().unwrap();

        // The single public call: the fresh tracked-fresh `RETRY_SIZE` leaf
        // class under `retry_only`, else the exhausted `target_size` class.
        let final_layout = if retry_only {
            tracker.assert_fresh(RETRY_SIZE);
            probe_layout(RETRY_SIZE)
        } else {
            layout
        };
        let (slots0, hits0) = GLOBAL.dbg_ingress_sweep_counters();
        #[cfg(feature = "alloc-stats")]
        let rescue0 = AllocCore::dbg_directory_rescue_oom_avoided();
        // SAFETY: nonzero layout; any issued block is freed exactly once
        // during cleanup below (`retry_only` asserts null instead).
        let rescued = unsafe { GLOBAL.alloc(final_layout) };
        let (slots1, hits1) = GLOBAL.dbg_ingress_sweep_counters();
        #[cfg(feature = "alloc-stats")]
        let rescue1 = AllocCore::dbg_directory_rescue_oom_avoided();
        if retry_only {
            assert!(
                rescued.is_null(),
                "with no useful pending RETRY_SIZE target the injected spill \
                 must surface as a graceful null"
            );
            // The retry scan after the failed carve is EXEMPT from the
            // ordinary sweep count: it may drain both remaining records, so
            // only the decoy-slot MISS floor is asserted.
            assert!(
                slots1 - slots0 >= 1,
                "the ordinary attempt must sweep at least the decoy slot \
                 (slots {slots0} -> {slots1})"
            );
            assert_eq!(
                hits1 - hits0,
                0,
                "neither remaining record holds a RETRY_SIZE block: every \
                 drained slot must be a MISS (hits {hits0} -> {hits1})"
            );
            assert_eq!(
                SmallSidecar::spill_failures_remaining_for_test(),
                0,
                "the injector must be fully consumed by the failed call"
            );
        } else {
            // Ordinary attempt only: EXACTLY ONE swept slot (the decoy, first
            // in ascending table order), a MISS.
            assert_eq!(
                slots1 - slots0,
                1,
                "the bounded sweep must take EXACTLY ONE notified slot — the \
                 decoy, first in ascending table order (slots {slots0} -> \
                 {slots1})"
            );
            assert_eq!(
                hits1 - hits0,
                0,
                "the swept decoy slot must be a MISS (hits {hits0} -> {hits1})"
            );
            assert!(
                !rescued.is_null(),
                "the FIRST ordinary call must recover the still-pending remote \
                 target"
            );
            assert_eq!(
                rescued as usize, target_addr,
                "the recovery must serve the pending remote target itself"
            );
            if !keep_refusal {
                assert_eq!(
                    SmallSidecar::spill_failures_remaining_for_test(),
                    0,
                    "the recovery must come from the injected spill failure's \
                     forced rescue, not from a successful fresh carve"
                );
            }
            #[cfg(feature = "alloc-stats")]
            {
                if keep_refusal {
                    assert!(
                        rescue1 - rescue0 >= 1,
                        "the production OOM branch must run the forced rescue \
                         (rescue_oom_avoided {rescue0} -> {rescue1})"
                    );
                }
            }
        }

        // Cleanup: everything issued on this thread, freed exactly once. The
        // decoy was OWNERSHIP-TRANSFERRED by its remote free — never freed
        // again. The `target_size` block was ownership-transferred by ITS
        // remote free; under `retry_only` it is NEVER re-issued (skipped), in
        // the recovery modes it comes back as `rescued` and is freed exactly
        // once through it. `rescued` is null under `retry_only` (never
        // deallocated).
        // SAFETY: every pointer freed here is a live allocation issued above.
        unsafe {
            for &p in &blocks {
                if p != target {
                    GLOBAL.dealloc(p, layout);
                }
            }
            if !retry_only {
                GLOBAL.dealloc(rescued, layout);
            }
        }
    });
    handle.join().unwrap();
}

#[test]
fn armed_oom_rescue_recovers_pending_target_behind_unrelated_notification() {
    run_isolated(
        "armed_oom_rescue_recovers_pending_target_behind_unrelated_notification",
        || run_rescue_scenario(DECOY_SIZE, TARGET_SIZE, true, false),
    );
}

// Skipped under `class-run-records` (changes first-run leaf bookkeeping, cf.
// `b4_r3_batch_issue_leaf_boundary.rs`); no CI matrix row enables it.
#[test]
#[cfg(not(feature = "class-run-records"))]
fn fresh_carve_spill_failure_recovers_pending_target_first_call() {
    run_isolated(
        "fresh_carve_spill_failure_recovers_pending_target_first_call",
        || run_rescue_scenario(DECOY_LEAF_SIZE, LEAF_TARGET_SIZE, false, false),
    );
}

#[test]
#[cfg(not(feature = "class-run-records"))]
fn spill_retry_returns_null_on_fresh_class() {
    run_isolated("spill_retry_returns_null_on_fresh_class", || {
        run_rescue_scenario(DECOY_SIZE, LEAF_TARGET_SIZE, false, true)
    });
}
