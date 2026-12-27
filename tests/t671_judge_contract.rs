//! Task #671: the std-only judge-contract test for the G1 wild judge's
//! opt-in scenario modules (`small_handoff`, `aligned_scenarios`,
//! `arm_alloc`), included verbatim via `#[path]` at this crate root with tiny
//! matching sibling definitions for everything they reference through
//! `super::`: `Run`, `Arm`, `Rng`, `thp_die`, and the two counting allocator
//! statics `MI` and `SEFER_DEFAULT` (`System`-backed behind a
//! `Mutex<Option<Trace>>` ledger, `None` = pristine face). No judge file is
//! modified. The `GlobalAlloc` impl never unwinds: invalid frees are
//! recorded as errors (and NOT forwarded to `System`) and asserted at the
//! test boundary. ONE sequential `#[test]` runs the whole contract:
//! - both handoff generic impls forward to DISTINCT faces, validate every
//!   free (live pointer identity + exact `Layout`) before forwarding, and
//!   every handed-off block is freed by a DIFFERENT thread (remote free);
//! - the cyclic deterministic `Rng` double at scale 1 yields the exact
//!   20000-step mix 6667 x 64 B / 6667 x 128 B / 6666 x 256 B (frozen
//!   checksum below);
//! - both aligned arms (`sefer_default` and `mi`) run both aligned cases
//!   (128/128 and 262144/65536) with exactly 256 allocs and 256 frees,
//!   peak 64 live blocks, no live blocks left, frees on the same thread;
//! - at every phase the unused face sees zero traffic.

#[allow(dead_code)] // the trait's `realloc` is required but never called here
#[path = "../examples/g1_wild_judge/arm_alloc.rs"]
mod arm_alloc;

#[path = "../examples/g1_wild_judge/small_handoff.rs"]
mod small_handoff;

#[path = "../examples/g1_wild_judge/aligned_scenarios.rs"]
mod aligned_scenarios;

use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::HashMap;
use std::sync::Mutex;
use std::thread::ThreadId;

use arm_alloc::ArmAlloc;
use run::Run;

/// The two audited arms of this contract; the included scenarios reject
/// anything else via their `matches!` gate.
mod arm {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub(super) enum Arm {
        SeferDefault,
        Mi,
    }
}

use arm::Arm;

/// Cyclic deterministic test double: `below(n)` walks 0, 1, ..., n-1 and
/// wraps, so the handoff's size draw cycles 0, 1, 2 over the 20000 steps.
mod scenarios {
    pub(super) struct Rng {
        pub(super) pos: usize,
    }

    impl Rng {
        pub(super) fn below(&mut self, n: usize) -> usize {
            assert!(n > 0, "Rng::below: n must be nonzero");
            let v = self.pos % n;
            self.pos += 1;
            v
        }
    }
}

/// Minimal per-run state: only the fields the included scenarios touch.
mod run {
    use super::arm::Arm;

    pub(super) struct Run {
        pub(super) arm: Arm,
        pub(super) ops: u64,
        pub(super) sum: u64,
        pub(super) live: usize,
    }

    impl Run {
        pub(super) fn new(arm: Arm) -> Self {
            Self {
                arm,
                ops: 0,
                sum: 0,
                live: 0,
            }
        }
    }
}

/// The scenarios' fail-closed exit gate; mirrors the judge's exit-2
/// `thp_die` contract (never reached on the supported Windows/Linux x86_64
/// hosts this test runs on).
fn thp_die(msg: &str) -> ! {
    panic!("t671_judge_contract: {msg}");
}

/// Ledger of one face: alloc/free counts and per-layout histograms, live
/// pointer identity with the exact `Layout` and allocating thread, peak live
/// block count, remote-free flag, and recorded (non-unwinding) errors.
#[derive(Clone)]
struct Trace {
    allocs: u64,
    frees: u64,
    peak_live: usize,
    /// Number of frees that came from a different thread than the alloc.
    remote_frees: u64,
    live: HashMap<usize, (Layout, ThreadId)>,
    per_layout: HashMap<(usize, usize), (u64, u64)>,
    bad_frees: u64,
    bad_free_msgs: Vec<String>,
}

impl Trace {
    fn new() -> Self {
        Self {
            allocs: 0,
            frees: 0,
            peak_live: 0,
            remote_frees: 0,
            live: HashMap::new(),
            per_layout: HashMap::new(),
            bad_frees: 0,
            bad_free_msgs: Vec::new(),
        }
    }
}

/// `None` = pristine face (const-initializable).
struct Counting(Mutex<Option<Trace>>);

impl Counting {
    fn lock(&self) -> std::sync::MutexGuard<'_, Option<Trace>> {
        // The ledger never unwinds while the guard is held (no panics in the
        // GlobalAlloc impl), so poisoning is not expected; recover the inner
        // data rather than panicking inside an allocator path.
        match self.0.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        }
    }
    fn snapshot(&self) -> Trace {
        let g = self.lock();
        match g.as_ref() {
            Some(t) => t.clone(),
            None => Trace::new(),
        }
    }
    /// Return the face to its pristine `None` state (single sequential
    /// test: nothing else can observe this face mid-reset).
    fn reset(&self) {
        *self.lock() = None;
    }
}

/// Unwinding is forbidden in a `GlobalAlloc` impl; every validation failure
/// is recorded in the ledger instead, and the invalid pointer is NEVER
/// forwarded to `System`.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        // SAFETY: `l` is the caller's valid layout; forwarded to `System`.
        let p = unsafe { System.alloc(l) };
        if !p.is_null() {
            let mut g = self.lock();
            let t = g.get_or_insert_with(Trace::new);
            t.allocs += 1;
            t.live.insert(p.addr(), (l, std::thread::current().id()));
            t.peak_live = t.peak_live.max(t.live.len());
            t.per_layout
                .entry((l.size(), l.align()))
                .or_insert((0, 0))
                .0 += 1;
        }
        p
    }

    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        let mut g = self.lock();
        let t = g.get_or_insert_with(Trace::new);
        let Some((pl, owner)) = t.live.remove(&p.addr()) else {
            t.bad_frees += 1;
            t.bad_free_msgs.push(format!(
                "free of a pointer not live on this face (addr {:p})",
                p
            ));
            return;
        };
        if pl.size() != l.size() || pl.align() != l.align() {
            // Re-insert so the block stays tracked (it is still live).
            t.live.insert(p.addr(), (pl, owner));
            t.bad_frees += 1;
            t.bad_free_msgs.push(format!(
                "free layout {}@{} != recorded {}@{}",
                l.size(),
                l.align(),
                pl.size(),
                pl.align(),
            ));
            return;
        }
        t.remote_frees += u64::from(owner != std::thread::current().id());
        t.frees += 1;
        t.per_layout
            .entry((l.size(), l.align()))
            .or_insert((0, 0))
            .1 += 1;
        drop(g);
        // SAFETY: `p` was validated above as a live block of exactly layout
        // `l` allocated from `System` by this face.
        unsafe { System.dealloc(p, l) };
    }
}

static MI: Counting = Counting(Mutex::new(None));
static SEFER_DEFAULT: Counting = Counting(Mutex::new(None));

// ---------------------------------------------------------------------------
// The two handoff generic impls: each forwards to a DISTINCT face.
// ---------------------------------------------------------------------------

struct FaceSefer;
struct FaceMi;

fn handoff_layout(size: usize) -> Layout {
    // The judge's handoff face allocates at ALIGN = 8.
    Layout::from_size_align(size, 8).expect("t671: invalid handoff layout")
}

impl ArmAlloc for FaceSefer {
    const DISPATCH: &'static str = "sefer_default";
    fn alloc(size: usize) -> *mut u8 {
        let l = handoff_layout(size);
        // SAFETY: `l` is a valid nonzero layout; the block is handed to the
        // consumer and freed exactly once through the same face.
        unsafe { SEFER_DEFAULT.alloc(l) }
    }
    fn dealloc(p: *mut u8, size: usize) {
        let l = handoff_layout(size);
        // SAFETY: `p` is a live block of `size` bytes from this face.
        unsafe { SEFER_DEFAULT.dealloc(p, l) };
    }
    fn realloc(_p: *mut u8, _old: usize, _new: usize) -> *mut u8 {
        panic!("t671: realloc is not exercised by this contract")
    }
}

impl ArmAlloc for FaceMi {
    const DISPATCH: &'static str = "mi";
    fn alloc(size: usize) -> *mut u8 {
        let l = handoff_layout(size);
        // SAFETY: `l` is a valid nonzero layout; the block is handed to the
        // consumer and freed exactly once through the same face.
        unsafe { MI.alloc(l) }
    }
    fn dealloc(p: *mut u8, size: usize) {
        let l = handoff_layout(size);
        // SAFETY: `p` is a live block of `size` bytes from this face.
        unsafe { MI.dealloc(p, l) };
    }
    fn realloc(_p: *mut u8, _old: usize, _new: usize) -> *mut u8 {
        panic!("t671: realloc is not exercised by this contract")
    }
}

fn face_of(arm: Arm) -> &'static Counting {
    match arm {
        Arm::SeferDefault => &SEFER_DEFAULT,
        Arm::Mi => &MI,
    }
}

// ---------------------------------------------------------------------------
// Scenario phases. One sequential test: BOTH faces are reset before each
// phase, so the unused face's totals must be exactly zero afterwards even
// though earlier phases used it.
// ---------------------------------------------------------------------------

const HANDOFF_STEPS: usize = 20_000;
/// The cyclic draw (0, 1, 2 repeated) over 20000 steps.
const HANDOFF_MIX: [u64; 3] = [6667, 6667, 6666];
const HANDOFF_SIZES: [usize; 3] = [64, 128, 256];
/// Frozen checksum (Python-verified): 6667*(0xA5*64) + 6667*(0xA4*128)
/// + 6666*(0xA7*256) — the sentinel is k ^ 0xA5, i.e. A5, A4, A7.
const HANDOFF_SUM: u64 = 495_342_016;

fn assert_clean(t: &Trace, what: &str) {
    assert_eq!(t.bad_frees, 0, "{what}: recorded invalid frees");
    assert!(t.bad_free_msgs.is_empty(), "{what}: recorded invalid frees");
}

fn phase<F: FnOnce()>(arm: Arm, what: &'static str, f: F) -> Trace {
    let used = face_of(arm);
    let unused = face_of(match arm {
        Arm::SeferDefault => Arm::Mi,
        Arm::Mi => Arm::SeferDefault,
    });
    used.reset();
    unused.reset();
    f();
    let after_used = used.snapshot();
    assert_clean(&after_used, what);
    let after_unused = unused.snapshot();
    assert_clean(&after_unused, what);
    assert_eq!(
        (after_unused.allocs, after_unused.frees),
        (0, 0),
        "{what}: unused face saw traffic"
    );
    after_used
}

fn handoff<A: ArmAlloc>(arm: Arm) {
    let t = phase(arm, "handoff", || {
        let mut run = Run::new(arm);
        let mut rng = scenarios::Rng { pos: 0 };
        small_handoff::small_handoff::<A>(&mut run, &mut rng, 1.0);
        assert_eq!(run.ops, HANDOFF_STEPS as u64, "handoff run.ops");
        assert_eq!(run.sum, HANDOFF_SUM, "handoff checksum");
    });
    assert_eq!(t.allocs, HANDOFF_STEPS as u64, "handoff alloc count");
    assert_eq!(t.frees, HANDOFF_STEPS as u64, "handoff free count");
    assert!(t.live.is_empty(), "handoff left live blocks");
    assert_eq!(
        t.remote_frees, HANDOFF_STEPS as u64,
        "handoff: every free must come from a different thread"
    );
    let mut expect = HashMap::new();
    for (k, &count) in HANDOFF_MIX.iter().enumerate() {
        expect.insert((HANDOFF_SIZES[k], 8), (count, count));
    }
    assert_eq!(t.per_layout, expect, "handoff exact layout histogram");
}

fn aligned_case(arm: Arm, case: fn(&mut Run, &mut scenarios::Rng, f64), key: (usize, usize)) {
    let t = phase(arm, "aligned", || {
        let mut run = Run::new(arm);
        let mut rng = scenarios::Rng { pos: 0 };
        case(&mut run, &mut rng, 1.0);
        assert_eq!(run.live, 0, "aligned run.live after drain");
        assert_eq!(run.ops, 512, "aligned run.ops (256 allocs + 256 frees)");
    });
    assert_eq!(t.allocs, 256, "aligned alloc count");
    assert_eq!(t.frees, 256, "aligned free count");
    assert_eq!(t.peak_live, 64, "aligned peak live blocks");
    assert!(t.live.is_empty(), "aligned left live blocks");
    assert!(
        t.remote_frees == 0,
        "aligned: every free must stay on the allocating thread"
    );
    assert_eq!(
        t.per_layout,
        HashMap::from([(key, (256u64, 256u64))]),
        "aligned exact layout histogram"
    );
}

/// Tiny-scale positive forcing: at a tiny positive scale both scenarios hit
/// their `.max(1)` floors — exactly one alloc + one free each.
fn tiny_scale<A: ArmAlloc>(arm: Arm) {
    let t = phase(arm, "tiny handoff", || {
        let mut run = Run::new(arm);
        let mut rng = scenarios::Rng { pos: 0 };
        small_handoff::small_handoff::<A>(&mut run, &mut rng, 0.000001);
        assert_eq!(run.ops, 1);
    });
    assert_eq!(
        (t.allocs, t.frees, t.peak_live, t.remote_frees),
        (1, 1, 1, 1)
    );
    assert_eq!(
        t.per_layout,
        HashMap::from([((64usize, 8usize), (1u64, 1u64))]),
        "tiny handoff layout"
    );
    let t = phase(arm, "tiny aligned", || {
        let mut run = Run::new(arm);
        let mut rng = scenarios::Rng { pos: 0 };
        aligned_scenarios::aligned_128(&mut run, &mut rng, 0.000001);
        assert_eq!(run.ops, 2);
        assert_eq!(run.live, 0);
    });
    assert_eq!(
        (t.allocs, t.frees, t.peak_live, t.remote_frees),
        (1, 1, 1, 0)
    );
    assert_eq!(
        t.per_layout,
        HashMap::from([((128usize, 128usize), (1u64, 1u64))])
    );
}

#[test]
fn t671_judge_contract() {
    // The two handoff generic impls forward to DISTINCT faces and carry
    // distinct dispatch labels.
    assert_ne!(FaceSefer::DISPATCH, FaceMi::DISPATCH);
    // Both handoff arm values pass the scenarios' audited-arm gate.
    handoff::<FaceSefer>(Arm::SeferDefault);
    handoff::<FaceMi>(Arm::Mi);
    // Both aligned arm values, each over both aligned layouts.
    for arm in [Arm::SeferDefault, Arm::Mi] {
        aligned_case(arm, aligned_scenarios::aligned_128, (128, 128));
        const SUPPORTED: bool = (cfg!(target_os = "linux") && cfg!(target_arch = "x86_64"))
            || (cfg!(target_os = "windows") && cfg!(target_arch = "x86_64"));
        if SUPPORTED {
            aligned_case(arm, aligned_scenarios::aligned_64k, (262144, 65536));
        } else {
            eprintln!("t671: skipping aligned_64k on an unsupported host");
        }
    }
    // Tiny-scale probes pair each face with its own arm.
    tiny_scale::<FaceSefer>(Arm::SeferDefault);
    tiny_scale::<FaceMi>(Arm::Mi);
}
