//! Task #671: the std-only judge-contract test for the G1 wild judge's
//! opt-in fragmentation scenario (`frag_mix`), included verbatim via
//! `#[path]` at this crate root with tiny matching sibling definitions for
//! everything it references through `super::`: `Run` (with generic
//! `alloc`/`free` mirroring `examples/g1_wild_judge/run.rs`), `Arm`, `Rng`
//! (the same cyclic deterministic double as `t671_judge_contract.rs`), the
//! `touch_pages` helper (mirroring `examples/g1_wild_judge/scenarios.rs`), and
//! the two counting allocator statics `MI` and `SEFER_DEFAULT`
//! (`System`-backed behind a `Mutex<Option<Trace>>` ledger, `None` =
//! pristine face). No judge file is modified. The `GlobalAlloc` impl never
//! unwinds: invalid frees are recorded as errors (and NOT forwarded to
//! `System`) and asserted at the test boundary. ONE sequential `#[test]`
//! runs the whole contract, for BOTH audited arms (`sefer_default` and `mi`)
//! at scale 1 and at a tiny positive scale:
//! - exact identical work: allocs, frees, ops, the frozen `run.sum` and the
//!   exact per-layout histogram (16 sizes, all alloc'd and freed exactly
//!   once each per the frozen counts below) — the frozen numbers come from a
//!   Python mirror of the cyclic double (`below(n)` walks 0..n-1 and wraps),
//!   independently cross-checked;
//! - mixed lifetimes: allocations resume after the first free
//!   (`allocs_after_first_free` equals the frozen churn count, so frees and
//!   refills interleave in place) and frees happen while the full slot set
//!   is live (peak live blocks == SLOTS before any free of the churn);
//! - mixed sizes: the histogram spans all 16 sizes of the fixed list;
//! - every free stays on the allocating thread (`remote_frees == 0`), no
//!   block is left live, and at every phase the unused face sees zero
//!   traffic.

#[allow(dead_code)] // the trait's `realloc` is required but never called here
#[path = "../examples/g1_wild_judge/arm_alloc.rs"]
mod arm_alloc;

#[path = "../examples/g1_wild_judge/frag_mix.rs"]
mod frag_mix;

use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::HashMap;
use std::sync::Mutex;
use std::thread::ThreadId;

use arm_alloc::ArmAlloc;
use run::Run;

/// The two audited arms of this contract; the scenario rejects anything else
/// via its `matches!` gate.
mod arm {
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub(super) enum Arm {
        SeferDefault,
        Mi,
    }
}

use arm::Arm;

/// Cyclic deterministic test double (identical to the t671 handoff
/// contract's): `below(n)` walks 0, 1, ..., n-1 and wraps.
mod scenarios {
    /// The `touch_pages` page step (scenarios.rs).
    const PAGE: usize = 4 << 10;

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

    /// Mirror of `examples/g1_wild_judge/scenarios.rs::touch_pages`: one
    /// written constant per 4 KiB page start in `[from, to)`, each folded
    /// into `run.sum`; the values are WRITTEN constants, never read-back
    /// memory, so they are identical across arms.
    pub(super) fn touch_pages(run: &mut super::run::Run, p: *mut u8, from: usize, to: usize) {
        let first = from.div_ceil(PAGE);
        let last = to.div_ceil(PAGE);
        for j in first..last {
            let v = j as u8;
            // SAFETY: `j * PAGE < to` (loop bound), so the byte is inside the
            // live block of at least `to` bytes.
            unsafe {
                p.add(j * PAGE).write_volatile(v);
            }
            run.sum = run.sum.wrapping_add(u64::from(v));
        }
    }
}

/// Minimal per-run state: only the fields the included scenario touches, with
/// the exact semantics of `examples/g1_wild_judge/run.rs` (the WJ_SPLIT /
/// WJ_PROF / WJ_SEGMODEL hooks are env-gated there and absent here).
mod run {
    use super::arm::Arm;
    use super::arm_alloc::ArmAlloc;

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
        pub(super) fn alloc<A: ArmAlloc>(&mut self, size: usize) -> *mut u8 {
            let p = A::alloc(size);
            assert!(!p.is_null(), "allocation of {size} bytes failed");
            // SAFETY: `p` is a fresh block of `size` >= 1 bytes.
            unsafe {
                p.write(size as u8);
                p.add(size - 1).write(1);
            }
            self.ops += 1;
            self.live += size;
            self.sum = self.sum.wrapping_add(size as u64);
            p
        }
        pub(super) fn free<A: ArmAlloc>(&mut self, p: *mut u8, size: usize) {
            // SAFETY: `p` is a live block of `size` bytes written by `alloc`.
            self.sum = self.sum.wrapping_add(unsafe { p.read() } as u64);
            A::dealloc(p, size);
            self.ops += 1;
            self.live -= size;
        }
    }
}

/// Ledger of one face: alloc/free counts and per-layout histograms, live
/// pointer identity with the exact `Layout` and allocating thread, peak live
/// block count, remote-free flag, mixed-lifetime interleave counter, and
/// recorded (non-unwinding) errors.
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
    /// Set at the first valid free; every later alloc counts the interleave.
    first_free_seen: bool,
    allocs_after_first_free: u64,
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
            first_free_seen: false,
            allocs_after_first_free: 0,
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
            if t.first_free_seen {
                t.allocs_after_first_free += 1;
            }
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
        t.first_free_seen = true;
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
// The two faces: each forwards to a DISTINCT counting static.
// ---------------------------------------------------------------------------

struct FaceSefer;
struct FaceMi;

fn frag_layout(size: usize) -> Layout {
    // The judge's arm face allocates at ALIGN = 8.
    Layout::from_size_align(size, 8).expect("t671b: invalid layout")
}

impl ArmAlloc for FaceSefer {
    const DISPATCH: &'static str = "sefer_default";
    fn alloc(size: usize) -> *mut u8 {
        let l = frag_layout(size);
        // SAFETY: `l` is a valid nonzero layout; the block is freed exactly
        // once through the same face.
        unsafe { SEFER_DEFAULT.alloc(l) }
    }
    fn dealloc(p: *mut u8, size: usize) {
        let l = frag_layout(size);
        // SAFETY: `p` is a live block of `size` bytes from this face.
        unsafe { SEFER_DEFAULT.dealloc(p, l) };
    }
    fn realloc(_p: *mut u8, _old: usize, _new: usize) -> *mut u8 {
        panic!("t671b: realloc is not exercised by this contract")
    }
}

impl ArmAlloc for FaceMi {
    const DISPATCH: &'static str = "mi";
    fn alloc(size: usize) -> *mut u8 {
        let l = frag_layout(size);
        // SAFETY: `l` is a valid nonzero layout; the block is freed exactly
        // once through the same face.
        unsafe { MI.alloc(l) }
    }
    fn dealloc(p: *mut u8, size: usize) {
        let l = frag_layout(size);
        // SAFETY: `p` is a live block of `size` bytes from this face.
        unsafe { MI.dealloc(p, l) };
    }
    fn realloc(_p: *mut u8, _old: usize, _new: usize) -> *mut u8 {
        panic!("t671b: realloc is not exercised by this contract")
    }
}

fn face_of(arm: Arm) -> &'static Counting {
    match arm {
        Arm::SeferDefault => &SEFER_DEFAULT,
        Arm::Mi => &MI,
    }
}

// ---------------------------------------------------------------------------
// Frozen expectations. All numbers come from a Python mirror of the cyclic
// `Rng` double over the exact scenario algorithm (fill 4096 slots from the
// cyclic 16-size list; churn rounds free+refill short slots on the coin;
// final drain), independently cross-checked with a closed-form recount of the
// per-size alloc multiset (fill 256 per size plus the frozen churn counts).
// ---------------------------------------------------------------------------

/// Peak live blocks of the slot set.
const SLOTS: usize = 4096;
/// The fixed size list; the contract asserts the exact histogram below, so a
/// change to the list or its order fails here.
const HIST_SIZES: [usize; 16] = [
    16, 24, 32, 48, 64, 96, 128, 192, 256, 512, 1024, 2048, 4096, 8192, 16384, 65536,
];

#[derive(Clone, Copy)]
struct FragExpect {
    allocs: u64,
    frees: u64,
    churn: u64,
    ops: u64,
    sum: u64,
    after_first_free: u64,
}

/// Scale 1.0 (8 churn rounds).
const SCALED: FragExpect = FragExpect {
    allocs: 28_671,
    frees: 28_671,
    churn: 24_575,
    ops: 57_342,
    sum: 92_888_816,
    after_first_free: 24_575,
};

/// Tiny positive scale (rounds floor to 1).
const TINY: FragExpect = FragExpect {
    allocs: 7_167,
    frees: 7_167,
    churn: 3_071,
    ops: 14_334,
    sum: 33_736_688,
    after_first_free: 3_071,
};

/// Frozen per-size (alloc, free) counts at scale 1.0; sizes not listed are
/// checked through `HIST_SIZES` coverage below.
fn scaled_hist() -> HashMap<usize, (u64, u64)> {
    HashMap::from([
        (16usize, (3327u64, 3327u64)),
        (24, (256, 256)),
        (32, (3328, 3328)),
        (48, (256, 256)),
        (64, (3328, 3328)),
        (96, (256, 256)),
        (128, (3328, 3328)),
        (192, (256, 256)),
        (256, (3328, 3328)),
        (512, (256, 256)),
        (1024, (3328, 3328)),
        (2048, (256, 256)),
        (4096, (3328, 3328)),
        (8192, (256, 256)),
        (16384, (3328, 3328)),
        (65536, (256, 256)),
    ])
}

/// Frozen per-size (alloc, free) counts at the tiny scale.
fn tiny_hist() -> HashMap<usize, (u64, u64)> {
    HashMap::from([
        (16usize, (639u64, 639u64)),
        (24, (256, 256)),
        (32, (640, 640)),
        (48, (256, 256)),
        (64, (640, 640)),
        (96, (256, 256)),
        (128, (640, 640)),
        (192, (256, 256)),
        (256, (640, 640)),
        (512, (256, 256)),
        (1024, (640, 640)),
        (2048, (256, 256)),
        (4096, (640, 640)),
        (8192, (256, 256)),
        (16384, (640, 640)),
        (65536, (256, 256)),
    ])
}

fn assert_clean(t: &Trace, what: &str) {
    assert_eq!(t.bad_frees, 0, "{what}: recorded invalid frees");
    assert!(t.bad_free_msgs.is_empty(), "{what}: recorded invalid frees");
}

fn frag_case<A: ArmAlloc>(arm: Arm, what: &'static str, scale: f64, want: FragExpect) -> Trace {
    let used = face_of(arm);
    let unused = face_of(match arm {
        Arm::SeferDefault => Arm::Mi,
        Arm::Mi => Arm::SeferDefault,
    });
    used.reset();
    unused.reset();
    let mut run = Run::new(arm);
    let mut rng = scenarios::Rng { pos: 0 };
    frag_mix::frag_mix::<A>(&mut run, &mut rng, scale);
    assert_eq!(run.ops, want.ops, "{what}: run.ops");
    assert_eq!(run.sum, want.sum, "{what}: run.sum checksum");
    assert_eq!(run.live, 0, "{what}: run.live after the drain");
    let after_used = used.snapshot();
    assert_clean(&after_used, what);
    let after_unused = unused.snapshot();
    assert_clean(&after_unused, what);
    assert_eq!(
        (after_unused.allocs, after_unused.frees),
        (0, 0),
        "{what}: unused face saw traffic"
    );
    assert_eq!(after_used.allocs, want.allocs, "{what}: alloc count");
    // Conservation: every alloc beyond the 4096-slot fill is one churn
    // refill (frozen), so allocs - fill == churn exactly.
    assert_eq!(
        after_used.allocs - SLOTS as u64,
        want.churn,
        "{what}: allocs beyond the fill must equal the churn count"
    );
    assert_eq!(after_used.frees, want.frees, "{what}: free count");
    assert_eq!(after_used.peak_live, SLOTS, "{what}: peak live blocks");
    assert!(
        after_used.live.is_empty(),
        "{what}: live blocks left after the drain"
    );
    assert_eq!(
        after_used.remote_frees, 0,
        "{what}: every free must stay on the allocating thread"
    );
    assert_eq!(
        after_used.allocs_after_first_free, want.after_first_free,
        "{what}: allocs must resume after the first free (mixed lifetimes)"
    );
    assert!(
        want.after_first_free > 0,
        "{what}: the frozen expectation itself must interleave"
    );
    after_used
}

fn check_hist(t: &Trace, want: HashMap<usize, (u64, u64)>, what: &str) {
    let want_keyed: HashMap<(usize, usize), (u64, u64)> = want
        .iter()
        .map(|(size, counts)| ((*size, 8usize), *counts))
        .collect();
    assert_eq!(t.per_layout, want_keyed, "{what}: exact layout histogram");
    // Mixed sizes: every entry of the fixed list is present with traffic.
    for size in HIST_SIZES {
        let (a, f) = want[&size];
        assert!(
            a > 0 && f > 0,
            "{what}: size {size} missing from the histogram"
        );
    }
}

#[test]
fn t671b_judge_contract() {
    // The two faces forward to DISTINCT counting statics and carry distinct
    // dispatch labels.
    assert_ne!(FaceSefer::DISPATCH, FaceMi::DISPATCH);
    // Both audited arms at scale 1.0: exact identical work, mixed lifetimes,
    // mixed sizes, same-thread frees, drained to zero.
    let sefer = frag_case::<FaceSefer>(Arm::SeferDefault, "frag scaled sefer", 1.0, SCALED);
    check_hist(&sefer, scaled_hist(), "frag scaled sefer");
    let mi = frag_case::<FaceMi>(Arm::Mi, "frag scaled mi", 1.0, SCALED);
    check_hist(&mi, scaled_hist(), "frag scaled mi");
    // The two arms performed identical work: same frozen counts, same
    // checksum, same histogram (asserted above against the same constants).
    assert_eq!(sefer.allocs, mi.allocs);
    assert_eq!(sefer.frees, mi.frees);
    assert_eq!(sefer.per_layout, mi.per_layout);
    // Tiny positive scale: the rounds floor keeps the scenario valid.
    let sefer = frag_case::<FaceSefer>(Arm::SeferDefault, "frag tiny sefer", 0.000_001, TINY);
    check_hist(&sefer, tiny_hist(), "frag tiny sefer");
    let mi = frag_case::<FaceMi>(Arm::Mi, "frag tiny mi", 0.000_001, TINY);
    check_hist(&mi, tiny_hist(), "frag tiny mi");
}
