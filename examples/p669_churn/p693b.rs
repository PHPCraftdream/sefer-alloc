//! P693B (task #693) timed mode `p693b <stream>` (opt-in, Linux-only; see
//! `p669_churn.rs`'s module docs and `docs/perf/P693B_PREREG.md`).
//!
//! ONE sample per process (the workflow spawns the binary once per
//! sample): the exact `short` workload — 1024 blocks through the SAME
//! `p693_worker_vec` / `p693_alloc_all` / `p693_free_all` / `p693_drop_vec`
//! phase wrappers the `p693` native pass and the `short` cell use — run by
//! ONE scoped worker, with per-phase minor-fault snapshots
//! (`getrusage(RUSAGE_THREAD)` via `native::snapshot`, worker only) and
//! clocks (`thread_ns` = the worker's alloc+free loop, the P669
//! `work_ns` window; `wall_ns` = spawn-through-join, read by the caller).
//!
//! After the worker joins, the process reads its end RSS (`VmRSS`) and
//! peak RSS (`VmHWM`) from `/proc/self/status` through a fixed stack
//! buffer — no allocation between the measurement and the read, so the
//! numbers describe the sample's own residency (end = the post-exit-trim
//! state: the worker's `LeaseReleaseGuard` dropped inside the worker;
//! peak = the process-lifetime high-water mark).
//!
//! Every sample then proves its labelled mechanism ran, read back FROM
//! THE ALLOCATOR, and panics — i.e. fails the sample — on any mismatch:
//! - Sefer arms: the process-wide first-wins flag in force
//!   (`SeferAlloc::primordial_thp_published()`) must equal the
//!   compiled-in `p693b_primordial_thp` cfg; the printed
//!   `mech,<arm>,sefer,primordial_thp=on|off` line carries the readback
//!   for the runner to re-validate against the requested arm.
//! - `mi` arm: the linked mimalloc's `mi_version()` must be > 0; the
//!   printed `mech,<arm>,mimalloc,mi_version=<n>` line carries it.
//!
//! The workload path has NO per-arm branching: all three arms execute the
//! identical worker below; only the `#[global_allocator]` static differs
//! (see the three mutually-exclusive statics in `p669_churn.rs`).

use std::time::Instant;

/// The mode's own compiled-in arm label: the P693B arm set is
/// `production` / `production-thp` / `mi` (distinct from the five P669
/// arm labels, which share the binary but not this mode). The data and
/// mech lines echo it; the runner rejects a sample whose echo does not
/// match the arm it asked to run.
fn arm_label() -> &'static str {
    if cfg!(rp2_mimalloc) {
        "mi"
    } else if cfg!(p693b_primordial_thp) {
        "production-thp"
    } else {
        "production"
    }
}

/// Readback of the process-wide published primordial THP flag from the
/// allocator. `false` when the mechanism is compiled out (the flag cannot
/// be in force there) — never a silent `true`.
#[cfg(all(
    not(rp2_mimalloc),
    feature = "alloc-global",
    feature = "alloc-decommit"
))]
fn primordial_thp_published() -> bool {
    sefer_alloc::SeferAlloc::primordial_thp_published()
}

#[cfg(all(
    not(rp2_mimalloc),
    not(all(feature = "alloc-global", feature = "alloc-decommit"))
))]
fn primordial_thp_published() -> bool {
    false
}

/// The linked mimalloc's `mi_version()` — the labelled mechanism read
/// back from the allocator library itself (> 0 once the mimalloc runtime
/// is live in-process). Direct `extern "C"`, no new dependency and no
/// crate feature (the same no-libc-crate pattern as `native.rs`); the
/// mimalloc C library is linked by the `mi` arm's own global allocator.
#[cfg(rp2_mimalloc)]
fn mi_version_checked() -> i32 {
    extern "C" {
        fn mi_version() -> i32;
    }
    // SAFETY: `mi_version` is a pure C query over the linked mimalloc
    // runtime; it takes no arguments and retains nothing.
    let v = unsafe { mi_version() };
    assert!(v > 0, "the mimalloc runtime must report its version");
    v
}

/// The mechanism line for the `mi` arm.
#[cfg(rp2_mimalloc)]
fn mech_line() -> String {
    let v = mi_version_checked();
    format!("mech,{},mimalloc,mi_version={}", arm_label(), v)
}

/// The mechanism line for the Sefer arms: the flag read back from the
/// allocator must resolve AS LABELLED — the default (`production`) build
/// must read off, the `--cfg p693b_primordial_thp` build must read on —
/// before the sample is allowed to print anything.
#[cfg(not(rp2_mimalloc))]
fn mech_line() -> String {
    let published = primordial_thp_published();
    assert_eq!(
        published,
        cfg!(p693b_primordial_thp),
        "the primordial THP flag must resolve as labelled (read back from \
         the allocator): published={published}, compiled {}",
        if cfg!(p693b_primordial_thp) {
            "on"
        } else {
            "off"
        },
    );
    format!(
        "mech,{},sefer,primordial_thp={}",
        arm_label(),
        if published { "on" } else { "off" },
    )
}

fn elapsed_u64(t: Instant) -> u64 {
    u64::try_from(t.elapsed().as_nanos()).unwrap_or(u64::MAX)
}

/// The worker: the `short` phases in order (`vec`, `alloc`, `free`,
/// `drop`), each bracketed by thread-local fault snapshots; the alloc and
/// free phases are additionally bracketed by `Instant` — their sum is the
/// P669 `work_ns` window for a one-worker cell. Identical work for every
/// arm: the SAME `#[inline(never)]` phase wrappers the `p693` native pass
/// uses, with no per-arm branching anywhere below.
fn worker(stream: usize) -> (u64, [(u64, u64); 4]) {
    let mut phases = [(0u64, 0u64); 4];
    let pre_vec = super::native::snapshot();
    let mut v = super::p693_worker_vec();
    phases[0] = pre_vec.delta(super::native::snapshot());
    let pre_alloc = super::native::snapshot();
    let t = Instant::now();
    super::p693_alloc_all(stream, &mut v);
    let alloc_ns = elapsed_u64(t);
    phases[1] = pre_alloc.delta(super::native::snapshot());
    let pre_free = super::native::snapshot();
    let t = Instant::now();
    super::p693_free_all(&mut v);
    let free_ns = elapsed_u64(t);
    phases[2] = pre_free.delta(super::native::snapshot());
    let pre_drop = super::native::snapshot();
    super::p693_drop_vec(v);
    phases[3] = pre_drop.delta(super::native::snapshot());
    let thread_ns = alloc_ns
        .checked_add(free_ns)
        .expect("thread window overflow");
    (thread_ns, phases)
}

/// `(end, peak)` resident set of THIS process in KiB, read from
/// `/proc/self/status` (`VmRSS` / `VmHWM`) through a fixed stack buffer:
/// no heap allocation between the measurement and the read, so the read
/// cannot inflate what it reports. The kernel reports these fields in kB
/// units (KiB).
fn rss_kib() -> (u64, u64) {
    use std::io::Read;
    let mut f = std::fs::File::open("/proc/self/status").expect("open /proc/self/status");
    let mut buf = [0u8; 8192];
    let mut n = 0usize;
    loop {
        assert!(
            n < buf.len(),
            "/proc/self/status exceeds the 8 KiB stack buffer"
        );
        let r = f.read(&mut buf[n..]).expect("read /proc/self/status");
        if r == 0 {
            break;
        }
        n += r;
    }
    let text = core::str::from_utf8(&buf[..n]).expect("utf8 /proc/self/status");
    let field = |key: &str| -> u64 {
        let line = text
            .lines()
            .find(|l| l.starts_with(key))
            .unwrap_or_else(|| panic!("{key} missing from /proc/self/status"));
        line.split_whitespace()
            .nth(1)
            .and_then(|v| v.parse::<u64>().ok())
            .unwrap_or_else(|| panic!("unparsable {key} in /proc/self/status"))
    };
    (field("VmRSS:"), field("VmHWM:"))
}

/// Run ONE sample (this whole process is the sample): the workload, the
/// RSS reads, the mechanism readback, then the two output lines. The
/// caller (the workflow) spawns one fresh process per sample.
pub fn run(stream: usize) {
    // The three P693B arms are built from plain `production` only: a
    // production-fast build (extra features) or a diagnostic build
    // (counter instrumentation) must not silently pass itself off as a
    // timed clean arm.
    if cfg!(feature = "production-fast") {
        panic!("p693b arms are built from plain production only");
    }
    if cfg!(feature = "bench-internals") {
        panic!("p693b is a timed clean-arm mode: no internals instrumentation");
    }
    let wall = Instant::now();
    let (thread_ns, phases) = std::thread::scope(|s| {
        let h = s.spawn(move || worker(stream));
        h.join().expect("worker thread")
    });
    let wall_ns = elapsed_u64(wall);
    // AFTER the worker joined: the first heap materialisation has long
    // published the process-wide flag, and the RSS reads see the
    // post-exit-trim state.
    let (rss_end_kib, rss_peak_kib) = rss_kib();
    let mech = mech_line();
    println!(
        "p693b,{},{stream},1,{},{},{},{},{},{},{},{},{}",
        arm_label(),
        super::LIVE_SHORT,
        wall_ns,
        thread_ns,
        phases[0].0,
        phases[1].0,
        phases[2].0,
        phases[3].0,
        rss_end_kib,
        rss_peak_kib,
    );
    println!("{mech}");
}
