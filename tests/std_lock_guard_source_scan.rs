//! Task #272 step 3 — std lock / allocation-site source-scan guard.
//!
//! Scans the allocator-reachable source roots of the actual checkout (root `src/`, `sefer-registry`,
//! `sefer-alloc-core`, `sefer-segment`, `sefer-policy`, and platform crates `sefer-platform`,
//! `aligned-vmem`, `numa-shim`) for std synchronization primitives (Mutex/RwLock/Condvar/Barrier),
//! std once primitives (OnceLock/OnceCell/LazyLock/LazyStatic/standalone `Once`, identifier-bounded
//! so `Once` never matches inside `OnceLock`), `thread_local!`, std thread operations, and
//! allocation-capable std calls (Box/Vec/String construction, `format!`, `to_string`, `.collect`,
//! `vec!`, `.push(`, `std::io` calls, env reads, `System.alloc*`). Comments and string-literal
//! bodies are stripped first, so only executable code is scanned.
//!
//! Every hit must be consumed by an exact allowlist entry (repo-relative path, category, exact
//! code-site snippet, expected occurrence count). Hits are OCCURRENCE-level: every distinct
//! non-overlapping pattern match in the stripped executable text is its own hit (two same-pattern
//! matches on one line produce two hits with distinct columns), and overlapping alternate patterns
//! covering the same text range collapse to one hit. A NEW primitive or call site in any scanned
//! file — even in an already-allowlisted file — is not matched by any existing entry (entries bind
//! to a specific snippet with a fixed count, never blanket-allowed per file) and fails the test
//! until it is reviewed and allowlisted.
//!
//! SNIPPET-TO-OCCURRENCE COVERAGE (final-review remediation): matching is occurrence-range exact,
//! never line-substring. Each hit carries the byte [start, end) range of the matched occurrence on
//! its FULL untrimmed line; an allowlist snippet consumes a hit only if a byte range of the snippet
//! found on that line covers the ENTIRE occurrence range. Declaration-only snippets therefore cover
//! the decl token but not a same-line `Mutex::new(...)` initializer occurrence, so decl+initializer
//! entries are split into exact per-occurrence snippet entries; a count-preserving mutation control
//! below proves the old substring-line matcher would have silently consumed a mutated `RwLock` token
//! through a `Mutex` snippet. The SPANS platform-gate check is a TEXTUAL SOURCE PIN, not
//! control-flow analysis: it pins the exact reviewed gate expression (whitespace-normalized
//! equality) and the `return None;` inside that one gate block before the lock; it analyzes no Rust
//! semantics beyond this exact text and does not prove reachability.
//!
//! Regression counterfactual (explicit): the negative-control test below feeds synthetic
//! allocator-style source containing an UNREVIEWED `std::sync::Mutex` static, an
//! `UNREVIEWED.lock()` call site, and a heap-allocating `Vec::with_capacity` through the SAME
//! scanner helper used for the real checkout and asserts all of them are flagged. It also feeds a
//! fake Mutex inside a NESTED block comment and asserts it is ignored (the stripper tracks /* */
//! nesting depth). The real checkout scan above therefore FAILS if an unallowlisted Mutex or
//! allocating call is introduced into any scanned allocator source file.
//!
//! No cargo/crate code is touched; this test only reads files.

use std::fs;
use std::path::{Path, PathBuf};

/// Repo root (resolved from the package manifest dir at compile time).
fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
}

/// Allocator-reachable source roots justified by the completed external audit (workspace root `src/`,
/// the four core allocator crates on the GlobalAlloc path, and the allocator-reachable platform crates).
const SCAN_ROOTS: &[&str] = &[
    "src",
    "crates/core/sefer-registry/src",
    "crates/core/sefer-alloc-core/src",
    "crates/core/sefer-segment/src",
    "crates/core/sefer-policy/src",
    "crates/platform/sefer-platform/src",
    "crates/platform/aligned-vmem/src",
    "crates/platform/numa-shim/src",
];

/// Scan categories and the executable-code triggers for each.
#[rustfmt::skip]
const PATTERNS: &[(&str, &[&str])] = &[
    ("lock", &["Mutex", "RwLock", "Condvar", "Barrier"]),
    ("lockcall", &[".lock()"]),
    ("once", &["OnceLock", "OnceCell", "LazyLock", "LazyStatic", "Once"]),
    ("tls", &["thread_local"]),
    ("thread", &["thread::", "::spawn("]),
    (
        "alloc",
        &[
            "Box::", "Vec::", "String::", "format!", "to_string(", ".collect(",
            "vec!", ".push(", "std::io", "io::Error", "env::", "System.alloc",
        ],
    ),
];

/// One reviewed allowlist entry.
/// - `path`: repo-relative, forward slashes; `category`: scan category of the hit it covers.
/// - `site`: exact code snippet; it consumes an occurrence only when a byte range of the snippet
///   found on the hit's line covers the ENTIRE occurrence byte range (module header), so
///   declaration-only snippets do not cover same-line initializer occurrences — split those into
///   exact `Mutex::new` / `Condvar::new` / `OnceLock::new` entries.
/// - `count`: exact number of distinct OCCURRENCES (not lines) this entry may consume in this file.
///   Two same-pattern matches on one line are two occurrences and need count 2. A new use of the
///   same snippet is NOT covered (count is fixed), so any new call site in an existing allowlisted
///   file is still caught.
/// - `status`: "safe" (reviewed benign), "temporary" (documented temporary exception pending a
///   fix), or "known-risk" (documented temporary hazard); `reason`: per-entry reviewed rationale;
///   `platforms`: platforms the review covered / that can reach the site.
#[derive(Clone, Copy)]
struct Entry {
    path: &'static str,
    category: &'static str,
    site: &'static str,
    count: u32,
    status: &'static str,
    reason: &'static str,
    platforms: &'static str,
}

#[rustfmt::skip]
static ALLOWLIST: &[Entry] = &[
    // ---- root src: maintenance service (post-construction, user-called
    // start_maintenance only; GA never touches these) ----
    Entry { path: "src/global/maintenance_service.rs", category: "lock", site: "use std::sync::{Condvar, Mutex, MutexGuard}", count: 2, status: "safe", reason: "import only; OCCURRENCE counts: Condvar + Mutex (MutexGuard excluded by identifier boundary) = 2 on this line; locks are ctor/after-only via public start_maintenance; GA path never locks CONTROL/CHANGED (audit row 9)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "lock", site: "static CONTROL: Mutex<()>", count: 1, status: "safe", reason: "decl occurrence only (range-covered by this exact snippet); ctor/after-only maintenance control lock; never locked from GlobalAlloc (audit row 9)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "lock", site: "Mutex::new(())", count: 1, status: "safe", reason: "initializer occurrence on the CONTROL decl line, covered by its own exact snippet (occurrence-range matching); const Mutex::new, no runtime allocation", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "lock", site: "static CHANGED: Condvar", count: 1, status: "safe", reason: "decl occurrence only; maintenance wakeup condvar; parks are outside GA (audit row 9)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "lock", site: "Condvar::new()", count: 1, status: "safe", reason: "initializer occurrence on the CHANGED decl line, exact-snippet covered; const Condvar::new", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "lockcall", site: "CONTROL.lock()", count: 1, status: "safe", reason: "maintenance worker lock; reached only from start_maintenance (audit rows 9-10); macOS first-lock Box::pin is legal at start time", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "thread", site: "fn spawn_worker() -> std::io::Result<std::thread::JoinHandle<()>>", count: 1, status: "safe", reason: "worker spawn plumbing, start_maintenance-only (audit row 10)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "thread", site: "std::thread::Builder::new().spawn", count: 1, status: "safe", reason: "maintenance worker thread; ctor/after-only, never in GA (audit row 10)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "thread", site: "std::thread::park_timeout", count: 1, status: "safe", reason: "maintenance worker idle park; outside GA (audit row 9)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "alloc", site: "fn spawn_worker() -> std::io::Result<std::thread::JoinHandle<()>>", count: 1, status: "safe", reason: "std::io type reference only; start_maintenance-time allocations are legal (audit row 10)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/maintenance_service.rs", category: "alloc", site: "std::io::Error::from(std::io::ErrorKind::WouldBlock)", count: 2, status: "safe", reason: "OCCURRENCE counts: two std::io ranges on the line (io::Error overlaps collapse) = 2; io::Error construction at start_maintenance time only; std allocations legal there (audit row 10)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/sefer_alloc/maintenance/maintenance_start_error.rs", category: "alloc", site: "Spawn(std::io::Error)", count: 1, status: "safe", reason: "error variant carrying the spawn error; start_maintenance-time only (audit row 11)", platforms: "linux, windows, macos", }, // ---- root src: GA and exact object System.alloc plumbing ----
    Entry { path: "src/global/sefer_alloc/global_alloc.rs", category: "alloc", site: "std::alloc::System.alloc", count: 3, status: "safe", reason: "reviewed GA-entry System fallback calls (alloc/alloc_zeroed/realloc passthroughs); intentional raw System use, not a hidden std allocating helper", platforms: "linux, windows, macos", },
    Entry { path: "src/global/tls_heap.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "LOCAL/GUARD/SATURATION_GATE TLS; on std >= 1.93 (crate MSRV) dtor list lives on System, not the global allocator; publish-then-arm order kept as defence (audit row 13)", platforms: "linux, windows, macos", },
    Entry { path: "src/global/sefer_alloc/global_alloc.rs", category: "thread", site: "std::thread::panicking()", count: 1, status: "safe", reason: "panicking() query on the refusal path is allocation-free; no std lock or spawn", platforms: "linux, windows, macos", },
    Entry { path: "src/global/tls_heap.rs", category: "thread", site: "std::thread::panicking()", count: 1, status: "safe", reason: "panicking() query is allocation-free; no std lock or spawn", platforms: "linux, windows, macos", },
    Entry { path: "src/global/tls_heap.rs", category: "once", site: "std::sync::OnceLock<Option<Key>> = std::sync::OnceLock::new()", count: 2, status: "safe", reason: "Cold bind only. The initializer calls glibc pthread_key_create without using the Rust allocator.", platforms: "linux (target_env gnu only)", }, // ---- sefer-registry ----
    Entry { path: "crates/core/sefer-registry/src/lib.rs", category: "thread", site: "use std::thread::yield_now", count: 1, status: "safe", reason: "allocation-free coordination import", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/fallback_hook.rs", category: "once", site: "use std::sync::OnceLock", count: 1, status: "safe", reason: "import for the fallback callback registration (audit row 7)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/fallback_hook.rs", category: "once", site: "callback: OnceLock<FallbackTryWithHeap>", count: 1, status: "safe", reason: "OnceLock decl; set() runs on every entry into the fallback heap, on the GA path: a load once initialized, std Once on the first call; on macOS and other queue-Once targets a contended first-call waiter on a thread without a std thread handle may allocate, see correctness item 294 (audit row 7)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/fallback_hook.rs", category: "once", site: "callback: OnceLock::new()", count: 1, status: "safe", reason: "const-style OnceLock::new; no allocation (audit row 7)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_registry/claim.rs", category: "thread", site: "std::thread::yield_now()", count: 1, status: "safe", reason: "allocation-free yield in claim retry loop", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_registry/claim.rs", category: "thread", site: "std::thread::panicking()", count: 2, status: "safe", reason: "panicking() query is allocation-free; no std lock or spawn", platforms: "linux, windows, macos", }, // ---- sefer-alloc-core ----
    Entry { path: "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs", category: "once", site: "use std::sync::OnceLock", count: 1, status: "safe", reason: "adaptive small-pool epoch clock import; double-gated behind alloc-decommit + small-pool-adaptive, compiled in `production` since task #282 (audit row 8)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs", category: "once", site: "static EPOCH: OnceLock<Instant>", count: 1, status: "safe", reason: "decl occurrence only; feature-gated (alloc-decommit + small-pool-adaptive) monotonic clock; OnceLock init is allocation-free where std Once is futex-based (Linux, Windows, BSDs); on macOS and other queue-Once targets a contended first-call waiter on a thread without a std thread handle may allocate, see correctness item 294; Instant::now allocates nothing (audit row 8)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs", category: "once", site: "OnceLock::new()", count: 1, status: "safe", reason: "initializer occurrence on the EPOCH decl line, exact-snippet covered; const-style OnceLock::new, no allocation (audit row 8)", platforms: "linux, windows, macos", }, // ---- sefer-segment: TLS counters/caches ----
    Entry { path: "crates/core/sefer-segment/src/segment/remote_bitmap/bitmap_scan.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "bench/test countdown Cells (bench-internals gated); production branch is a Relaxed Cell read, alloc-free (audit row 18)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/class_runs.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "LEAF_COPIES diagnostic counter (task #579) gated internals + bench-internals under class-run-records: const-init Cell of a Copy pair, no destructor, no lock, no allocation; read and written with try_with", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "FAIL_* countdown Cells gated internals + bench-internals; test-only (audit row 17)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs", category: "alloc", site: "System.alloc(layout)", count: 1, status: "safe", reason: "reviewed raw System chunk allocation for non-pool chunks; no std container allocation", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/blocks.rs", category: "alloc", site: "System.alloc", count: 2, status: "safe", reason: "reviewed raw System block allocations (directory blocks); no std container allocation", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "internals-gated failure-injection Cell; NOT test-only (final-review corrected): the cfg(feature = \"internals\") failure-injection Cell is consulted inside the real register_route path (route_directory.rs:625-634) when internals is enabled; the TLS is a fixed Cell with fixed in-slot storage — no heap, allocation-free (audit row 16)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs", category: "alloc", site: "System.alloc", count: 2, status: "safe", reason: "reviewed raw System allocations (LargeState, Entry); no std container allocation", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs", category: "lockcall", site: "shard.lock()", count: 3, status: "safe", reason: "custom allocation-free ShardLock (AtomicBool + UnsafeCell), NOT std Mutex; the codebase avoids std Mutex on GA exactly because of the macOS first-lock allocation (audit row 19)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs", category: "lockcall", site: "shard_index(key)].lock()", count: 1, status: "safe", reason: "custom allocation-free ShardLock lock site in dbg probe; not std Mutex (audit row 19)", platforms: "linux, windows, macos", }, // ---- sefer-segment: terminal publication gate (miri-only) ----
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lock", site: "use std::sync::{Condvar, Mutex}", count: 2, status: "safe", reason: "import; OCCURRENCE counts: Condvar + Mutex = 2 on this line; module cfg-gated to miri + internals + bench-internals, compiled out of ordinary builds (audit row 12)", platforms: "linux, windows, macos (miri-only module)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lock", site: "static STATE: Mutex<State>", count: 1, status: "safe", reason: "decl occurrence only; miri-only gate static; not compiled into production (audit row 12)", platforms: "linux, windows, macos (miri-only module)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lock", site: "Mutex::new(State {", count: 1, status: "safe", reason: "initializer occurrence on the STATE decl line, exact-snippet covered; miri-only, not compiled into production (audit row 12)", platforms: "linux, windows, macos (miri-only module)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lock", site: "static CHANGED: Condvar", count: 1, status: "safe", reason: "decl occurrence only; miri-only gate condvar; not compiled into production (audit row 12)", platforms: "linux, windows, macos (miri-only module)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lock", site: "Condvar::new()", count: 1, status: "safe", reason: "initializer occurrence on the CHANGED decl line, exact-snippet covered; miri-only (audit row 12)", platforms: "linux, windows, macos (miri-only module)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_protocol/terminal_publication_gate.rs", category: "lockcall", site: "STATE.lock()", count: 6, status: "safe", reason: "six lock sites inside the miri-only gate; compiled out of ordinary builds (audit row 12)", platforms: "linux, windows, macos (miri-only module)", }, // ---- sefer-segment: route state TLS and System plumbing ----
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/route_pin_cache.rs", category: "tls", site: "thread_local!", count: 2, status: "safe", reason: "loom variant + std variant of pin-cache TLS; const-init Cell/RefCell, TLS slot creation allocates nothing; exit Drop touches allocator-owned state by design (audit row 14)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/shard_lock.rs", category: "thread", site: "std::thread::yield_now()", count: 2, status: "safe", reason: "allocation-free backoff yield inside the custom spin lock tests/loop", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "test-only countdown Cell (always compiled but a plain Cell: no lock, no alloc) (audit row 15)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar.rs", category: "alloc", site: "System.alloc", count: 1, status: "safe", reason: "reviewed raw System allocation of sidecar header struct; no std container allocation", platforms: "linux, windows, macos", }, // ---- sefer-segment: SPANS slab span pool (re-derived safe, task #272 phase 1) ----
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs", category: "lock", site: "use std::sync::Mutex", count: 1, status: "safe", reason: "import for SPANS; slab reachability is compile-time closed off the slab platforms: SLAB_ADVICE_SUPPORTED (small_sidecar_backing.rs:83-85) is cfg!(any(target_os = \"linux\", target_os = \"android\")) AND the decommit probe, with `const _: () = assert!(!SLAB_ADVICE_SUPPORTED)` (:86-87) pinning it compile-time false outside linux/android; take_slab_span (:220) returns None BEFORE touching SPANS when it is false", platforms: "linux/android (only platforms where the gate can open); compile-time false elsewhere (const assert :86)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs", category: "lock", site: "static SPANS: Mutex<SpanPool>", count: 1, status: "safe", reason: "SPANS decl occurrence only; const-style Mutex::new with an all-zero SpanPool (:107-115) has no runtime cost on any platform and no allocation; reachability follows the same compile-time gate as the import entry (SLAB_ADVICE_SUPPORTED false outside linux/android, take_slab_span :220 returns None before locking)", platforms: "decl only: no runtime cost on any platform", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs", category: "lock", site: "Mutex::new(SpanPool {", count: 1, status: "safe", reason: "initializer occurrence on the SPANS decl line (:107), exact-snippet covered; const-style init, no runtime allocation on any platform", platforms: "decl only: no runtime cost on any platform", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs", category: "lockcall", site: "SPANS.lock()", count: 5, status: "safe", reason: "five lock sites after task #664: take_slab_span (locks only after the SLAB_ADVICE_SUPPORTED/threshold/refused gate passes), the task #664 cold path's cold_take retake (the lock is DELIBERATELY RELEASED across the kernel-side reserve/probe/advise, then retaken to recheck the pool even on an injected refusal, so a temporary mmap failure stays non-sticky), the RAII ReservePermit::drop cold release (re-acquires SPANS to decrement in_flight; every cold-path return drops the pool guard before the permit, so the retake cannot self-deadlock), the PAIRED give path give_slab_span, and the Linux-only bench reserve reader slab_pool_reserve_counts_for_test (gated internals + bench-internals + target_os = linux). give_slab_span is reachable only for SmallSidecarBacking::Slab backings, created exclusively when take_slab_span returned Some behind the same gate, so on non-linux/android no Slab backing can ever exist and the give lock is unreachable. On linux/android std Mutex uses the futex backend and allocates nothing", platforms: "linux/android (futex backend, no allocation, brief GA blocking point); all five sites unreachable/compiled-out on macos/windows by the compile-time gate", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs", category: "tls", site: "std::thread_local!", count: 3, status: "safe", reason: "three test-only TLS Cells — REFUSE_SLAB_ADVICE_FOR_TEST, FAIL_SLAB_ZERO_PROBE_FOR_TEST (both cfg(all(feature = \"internals\", feature = \"bench-internals\"))) and the task #664 test-only RESERVE_HOOK_FOR_TEST stage hook (additionally gated target_os linux; a const-init Cell<Option<fn(Option<usize>) -> bool>> with fixed in-slot storage, read with try_with, no lock, no allocation, never compiled under default features)", platforms: "test/bench builds with internals + bench-internals only", }, // ---- sefer-segment: leaf slab pool (Linux-only reach, verified) ----
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lock", site: "use std::sync::{Condvar, Mutex}", count: 2, status: "safe", reason: "task #664 import; OCCURRENCE counts: Condvar + Mutex = 2 on this line; pool take/give are only called from leaf_classes pool_take/pool_give under from_pool = cfg!(target_os = \"linux\") && chunk >= POOL_FROM_CHUNK (leaf_classes.rs), so the pool is unreachable on macOS/Windows", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lock", site: "static POOL: Mutex<Pool>", count: 1, status: "safe", reason: "POOL decl occurrence only; Linux-only reachability (from_pool gate), decl itself has no runtime cost", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lock", site: "Mutex::new(Pool {", count: 1, status: "safe", reason: "initializer occurrence on the POOL decl line, exact-snippet covered; Linux-only reachability, const-style init no allocation", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lock", site: "static RESERVATION_DONE: Condvar", count: 1, status: "safe", reason: "task #664 wakeup condvar decl occurrence only; signalled by ReservePermit::drop when a cold candidate finishes so a waiter rechecks; const Condvar::new, no allocation, no park on the GA hit path; Linux-only reachability (from_pool gate)", platforms: "linux (only reachable platform); Linux futex Condvar, no allocation", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lock", site: "Condvar::new()", count: 1, status: "safe", reason: "initializer occurrence on the RESERVATION_DONE decl line, exact-snippet covered; const-style Condvar::new, no allocation (Linux futex backend)", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "tls", site: "std::thread_local!", count: 1, status: "safe", reason: "task #664 test-only RESERVE_HOOK stage hook TLS (cfg target_os = linux + internals + bench-internals): const-init Cell<Option<fn(Option<usize>) -> bool>> with fixed in-slot storage, read with try_with, no lock, no allocation, never compiled under default features", platforms: "test/bench builds with internals + bench-internals, Linux only", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "lockcall", site: "POOL.lock()", count: 5, status: "safe", reason: "five lock sites after task #664: take (leaf hits stay under the lock exactly as before), the task #664 cold path's cold_take retake (the lock is DELIBERATELY RELEASED across the kernel-side reserve/advise, then retaken to recheck avail/returned even on an injected refusal, so reserve failure is non-sticky), the RAII ReservePermit::drop cold release (retakes POOL to decrement in_flight and notify_all a waiter; the cold path drops the pool guard before the permit, so the retake cannot self-deadlock), give, and the internals-only counts lock; reachable ONLY via leaf_classes from_pool gate = target_os linux; on Linux std Mutex/Condvar use the futex backend (allocation-free). Audit's macOS-hazard hypothesis for these sites was checked against the caller and REJECTED: not macOS-reachable. Watch-item: if the gate is ever widened to macOS, this becomes a known first-lock hazard like SPANS and this entry must be downgraded", platforms: "linux (futex, no alloc); not reachable on macos/windows (cfg gate verified in caller)", }, // ---- sefer-segment: internals-gated hash harness (test-only) ----
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "alloc", site: "self.push(slab)", count: 1, status: "safe", reason: "Pool::push links a slab header into the intrusive avail list (a fresh or returned slab in refill); two pointer writes under the pool lock, no container and no allocation", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "alloc", site: "p.push(slab)", count: 1, status: "safe", reason: "task #664 cold path: the same intrusive-list link for a freshly adopted slab, two pointer writes under the retaken pool lock, no container and no allocation", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/leaf_slab.rs", category: "alloc", site: "p.push(at)", count: 1, status: "safe", reason: "Pool::push links a slab header into the intrusive avail list (a full slab that got a chunk back in give); two pointer writes under the pool lock, no container and no allocation", platforms: "linux (only reachable platform)", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/lookup_diag.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "bench-internals-only diagnostic counters (task #362): const-init core::cell::Cell of Copy data; TLS slot creation allocates nothing, no destructor is registered, no lock; every bump is a no-op unless the diagnostic is enabled", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/support/facade/flush_lookup_diag.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "bench-internals-only diagnostic counters (task #362): const-init core::cell::Cell of Copy data; TLS slot creation allocates nothing, no destructor is registered, no lock; every bump is a no-op unless the diagnostic is enabled (flush-scoped window)", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "once", site: "use std::sync::OnceLock", count: 1, status: "safe", reason: "import for the process-once WJ_FLUSH_ABLATE decision; bench-internals + fastbin + alloc-global diagnostic (task #410, P427 flush ablation); never compiled into production", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "once", site: "static ENV_DECISION: OnceLock<u8>", count: 1, status: "safe", reason: "decl occurrence only; the decision is settled by the judge at startup, before the first workload allocation, and is read lock-free afterwards; bench-internals + fastbin + alloc-global diagnostic (task #410, P427 flush ablation); never compiled into production", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "once", site: "OnceLock::new()", count: 1, status: "safe", reason: "initializer occurrence on the ENV_DECISION decl line, exact-snippet covered; const-style OnceLock::new, no allocation", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "one const-init TLS state of core Cells plus a ManuallyDrop buffer handle: no destructor is registered (the buffer is released explicitly after replay), slot creation allocates nothing, no lock; the only access inside the allocator's free path is a Cell load (ablate_active); the buffer Vec is touched there only after the judge armed it outside the window", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "alloc", site: "Vec::new()", count: 2, status: "safe", reason: "empty-Vec handle in the const TLS initializer and the explicit release after replay; neither allocates (a Vec::new() allocates nothing); bench-internals + fastbin + alloc-global diagnostic (task #410, P427 flush ablation); never compiled into production", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "alloc", site: "Vec::with_capacity", count: 1, status: "safe", reason: "the arm-time buffer allocation: runs only from the judge or an integration test strictly OUTSIDE any measured window and never from the allocator's own alloc or free path (arm_forced is called by the diagnostic facade); bench-internals + fastbin + alloc-global diagnostic (task #410, P427 flush ablation); never compiled into production", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs", category: "alloc", site: "std::env::var", count: 1, status: "safe", reason: "one process-once RAW var_os read of WJ_FLUSH_ABLATE at judge startup (env_decision; snippet covers the var_os occurrence — P428 made the read raw so non-Unicode values classify INVALID instead of silently absent), never on an allocation or free path; bench-internals + fastbin + alloc-global diagnostic (task #410, P427 flush ablation); never compiled into production", platforms: "linux, windows, macos", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_table/impl_group/harness.rs", category: "alloc", site: "vec!", count: 5, status: "safe", reason: "test-only SegmentHashHarness fixtures; module is #[cfg(feature = \"internals\")] (segment_table_impl.rs), compiled out of production; vec! allocations never on GA path", platforms: "test builds only (feature internals)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/route_slots.rs", category: "alloc", site: "System.alloc", count: 1, status: "safe", reason: "reviewed raw System allocation of a route slot; no std container allocation", platforms: "linux, windows, macos", }, // ---- sefer-platform ----
    Entry { path: "crates/platform/sefer-platform/src/fatal.rs", category: "alloc", site: "use std::io::Write", count: 3, status: "safe", reason: "import in each of the three cfg variants (unix, windows, other) of the best-effort stderr write; terminal abort path only (audit row 21)", platforms: "linux, windows, macos", },
    Entry { path: "crates/platform/sefer-platform/src/fatal.rs", category: "alloc", site: "std::io::stderr().write_all", count: 1, status: "safe", reason: "best-effort fatal message before process::abort(); compiled only where neither unix nor windows (audit row 21)", platforms: "neither unix nor windows", },
    Entry { path: "crates/platform/sefer-platform/src/fatal.rs", category: "alloc", site: "std::io::stderr().as_raw_handle()", count: 1, status: "safe", reason: "asks the OS for the handle; takes no stderr lock and allocates nothing; the write goes to the raw handle", platforms: "windows", },
    Entry { path: "crates/platform/aligned-vmem/src/os/windows.rs", category: "alloc", site: "std::io::Error::last_os_error()", count: 2, status: "safe", reason: "GetLastError wrapped in an io::Error that holds only the code; no allocation, no lock. OCCURRENCE counts: 2 - the refusal classification of the plain aligned VirtualAlloc2 call and of the 64 KiB one (task #698)", platforms: "windows", }, // ---- aligned-vmem: bench internals / mock (test-only) ----
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs", category: "alloc", site: "Vec::new()", count: 1, status: "safe", reason: "bench_internals capture module; not on GA path (audit row 25)", platforms: "test/bench builds only", },
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "bench-internals + large-cache-idle-release gated pending release-cause tag: a thread-affine const-initialised Cell<(u8, usize)> (allocation-free, no lock, no cross-thread publication), mirroring the release-scope TLS; armed by the owner before a native release and consumed/reset by release_begin, read only by the judge capture (task #391)", platforms: "bench-internals + large-cache-idle-release builds", },
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/replay/advice_replay.rs", category: "alloc", site: "Vec::new()", count: 2, status: "safe", reason: "bench_internals replay locals; not on GA path (audit row 25)", platforms: "test/bench builds only", },
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/stream/release_scope.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "bench-internals gated release-scope TLS, NOT merely test-only (final-review corrected): it lives in the real release_large_mapping when feature bench-internals is enabled, with the capture shim additionally gated by AdviceCapture::native_available() && EVENTS.is_started (capture.rs:51-61) — conditionally reachable on real Large release/capture; fixed Cell<(usize, usize)> storage (release_scope.rs:7-9), allocation-free, not test-only (audit row 24)", platforms: "bench-internals builds; conditional real Large release path", }, // ---- aligned-vmem: io::Error bridge (dormant watch-item) ----
    Entry { path: "crates/platform/aligned-vmem/src/error.rs", category: "alloc", site: "impl From<VmemError> for std::io::Error", count: 1, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected): From impl allocates on the io::Error::new/other payload branches (raw_os_error branch does not; error.rs:201-222: Some(code) fitting i32 -> from_raw_os_error, no payload box; high-code i32 conversion overflow -> Error::other; None + non-invalid reaches Error::other(e) at :221). IS allocator-reachable from real allocation paths: on native Linux x86-64/aarch64, small (alloc_core_small/reserve.rs:187, retry :197) and large (alloc_core_large.rs:572/574, retry :588/590) allocators under feature numa-aware call reserve_preferred_on_node (reserve_biased_on_node routes through the same method); alloc_core/platform/numa.rs:70-108 delegates non-NO_NODE to numa_shim::reserve_preferred_on_node (alloc-core Cargo.toml numa-aware enables numa-shim with vmem-integration); node < 64 reaches the shim, whose native impl (:1438-1444) rejects invalid-argument at :1439-1441 then calls Error::from at :1442 for other reserve errors; the numa_shim_mock branch (:891-897) does the same conversion under cfg when the error is non-invalid. On a non-invalid reservation error with no OS code, Error::other boxes the payload through the installed global allocator", platforms: "linux native x86-64/aarch64 (feature numa-aware/vmem-integration, valid node != NO_NODE, node < 64) and numa_shim_mock builds; allocation on error conversion only", },
    Entry { path: "crates/platform/aligned-vmem/src/error.rs", category: "alloc", site: "std::io::Error::from_raw_os_error", count: 1, status: "safe", reason: "raw-OS-error repr (no payload box), no allocation; the ONLY alloc-free branch of the From impl (see the From impl entry above for the conditional risk on the other branches)", platforms: "linux, windows, macos", },
    Entry { path: "crates/platform/aligned-vmem/src/error.rs", category: "alloc", site: "std::io::Error::other(e)", count: 2, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected): OCCURRENCE counts: two std::io ranges on the line (io::Error overlaps collapse) = 2; allocating io::Error construction (payload boxed through the global allocator). Error::other(e) at error.rs:221 is the ACTUAL non-invalid/no-OS-code outcome of the conversion (Some(code) fitting i32 -> from_raw_os_error, no box; high-code overflow -> Error::other). Allocator-reachable: native Linux x86-64/aarch64 small (alloc_core_small/reserve.rs:187/:197) and large (alloc_core_large.rs:572/574/:588/590) numa-aware paths with valid node != NO_NODE and node < 64 reach the shim (reserve_biased_on_node routes through the same method; alloc-core Cargo.toml numa-aware enables numa-shim with vmem-integration), which calls Error::from at numa-shim lib.rs:1442; on a non-invalid reservation error with no OS code, Error::other boxes the payload through the installed global allocator. The same conversion may occur in numa_shim_mock under cfg when the error is non-invalid (audit row 26)", platforms: "linux native x86-64/aarch64 (feature numa-aware/vmem-integration, valid node != NO_NODE, node < 64) and numa_shim_mock builds; allocation on error conversion", },
    Entry { path: "crates/platform/aligned-vmem/src/error.rs", category: "alloc", site: "std::io::Error::new(std::io::ErrorKind::InvalidInput, e)", count: 2, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected, separate precise condition): OCCURRENCE counts: two std::io ranges on the line (io::Error overlaps collapse) = 2; allocating io::Error construction (payload boxed through the global allocator). This entry is NOT reached from the shim callsites: both the numa-shim mock (:891-897) and the native Linux shim (:1438-1444) filter invalid_argument before conversion (rejected at :1439-1441, never reaching Error::from at :1442). The precise condition stays known-risk: a direct/external conversion of a VmemError invalid_argument with no OS code would hit Error::new(InvalidInput) and box the payload; generic callers can still convert it (audit row 26)", platforms: "public API surface: direct/external conversion of invalid_argument VmemError boxes the payload; not reached from the shim callsites (invalid_argument filtered first)", },
    Entry { path: "crates/platform/aligned-vmem/src/error.rs", category: "alloc", site: "std::io::Error::last_os_error()", count: 1, status: "safe", reason: "raw OS error fetch, no allocation", platforms: "linux, windows, macos", }, // ---- aligned-vmem: fault injection (feature-gated test-only) ----
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "use std::sync::Mutex", count: 1, status: "safe", reason: "import; module is #[cfg(feature = \"fault-injection\")], production path byte-identical with the feature off (audit row 22)", platforms: "test builds only (feature fault-injection); if enabled on macOS the same first-lock Box::pin class applies", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "static FAULT_STATE: Mutex<FaultState>", count: 1, status: "safe", reason: "decl occurrence only; fault-injection feature-gated static; non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "Mutex::new(FaultState {", count: 1, status: "safe", reason: "initializer occurrence on the FAULT_STATE decl line (:97), exact-snippet covered; feature-gated, non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "static RELEASE_FAULT_STATE: Mutex<ReleaseFaultState>", count: 1, status: "safe", reason: "decl occurrence only; fault-injection feature-gated static; non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "Mutex::new(ReleaseFaultState {", count: 1, status: "safe", reason: "initializer occurrence on the RELEASE_FAULT_STATE decl line (:270), exact-snippet covered; feature-gated, non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "static ADVISE_RANGE_FAULT_STATE: Mutex<FailNextState>", count: 1, status: "safe", reason: "fault-injection feature-gated static; non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "static RESIDENCY_SAMPLE_FAULT_STATE: Mutex<FailNextState>", count: 1, status: "safe", reason: "fault-injection feature-gated static; decl spans lines 332-333, this entry covers the first line (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lock", site: "Mutex::new(FailNextState { remaining: 0 })", count: 2, status: "safe", reason: "OCCURRENCE counts: 2 — this exact initializer appears on the ADVISE_RANGE_FAULT_STATE decl line and again on the RESIDENCY_SAMPLE_FAULT_STATE continuation line; const-evaluated Mutex::new, no runtime allocation at the decl; feature-gated, non-production (audit row 22)", platforms: "test builds only (feature fault-injection)", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lockcall", site: "FAULT_STATE.lock()", count: 2, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit): the two FAULT_STATE lock sites (fault_injection.rs:138 and :185) sit inside pub fn arm_fail_next/arm_fail_at AND the should_fail_commit consult path of try_commit_range's real branch. Under feature = \"fault-injection\" (an OPTIONAL PUBLIC feature, not test-only) these run on the real commit path; on macOS a std Mutex first lock allocates (OnceBox), so enabling fault-injection on a macOS self-hosting build puts an allocating lock inside allocator reach. Linux/Windows futex/SRWLOCK first lock is alloc-free (audit row 22)", platforms: "macOS + feature fault-injection: allocating first lock; linux/windows: alloc-free futex/SRWLOCK", },
    Entry { path: "crates/platform/aligned-vmem/src/fault_injection.rs", category: "lockcall", site: ".lock()", count: 8, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected): the 8 lock-call sites are four RELEASE_FAULT_STATE locks (arm_fail_next_release :278-283, arm backend :290-294, should_fail_release :298-307, should_fail_release_backend_result :311-320) and four advice/residency mutex locks (arm :350-354/:366-370, consult :387-395/:412-420). should_fail_decommit is NOT a lock site: it uses FAIL_NEXT_DECOMMIT: AtomicU32.fetch_update (fault_injection.rs:250-260), no mutex (old reason wrongly attributed it). fault-injection is an OPTIONAL PUBLIC feature (feature-gated pub mod, lib.rs:193-195). Allocator-reachable consult locks: should_fail_release is consulted from api/release.rs:173 (the checked release, before the syscall) and should_fail_release_backend_result from os/windows.rs:401 (the backend result, Windows) whenever fault-injection is enabled; Reservation::drop (reservation.rs:1566) uses the UNCHECKED release_reservation path and consults neither; the arming locks (arm_fail_next_release, arm backend, advise/residency arm) sit outside allocator reach unless a caller arms during an allocation window. On macOS with feature = \"fault-injection\" the reached locks allocate on first lock (std Mutex OnceBox); Linux/Windows futex/SRWLOCK first locks are alloc-free. Count fixed so any new lock call site in this file still fails the scan (audit row 22)", platforms: "macOS + feature fault-injection: allocating consult lock on the checked release; linux/windows: alloc-free", }, // ---- aligned-vmem: mock / miri (test-only) ----
    Entry { path: "crates/platform/aligned-vmem/src/mock.rs", category: "tls", site: "thread_local!", count: 1, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, corrects the old \"never heap\" claim): the decl itself is const-init, BUT CALLS is RefCell<Vec<Call>> (mock.rs:228-230), NOT fixed in-place storage, and record (mock.rs:326-341) is invoked from the GlobalAlloc path: CALLS.try_with(|c| c.borrow_mut().push(call)) at mock.rs:337 — Vec::push grows the buffer through the INSTALLED global allocator, which may re-enter this crate. The RECORDING Cell guard prevents reentrant BorrowMutError, not allocation (its own doc, mock.rs:302-306, states combining aligned_vmem_mock with a self-hosting allocator remains unsafe). Trigger = build-time cfg aligned_vmem_mock (NOT a Cargo feature; set via RUSTFLAGS, can combine with any allocator) + mock recording reached while the consumer's global allocator is this crate", platforms: "cfg aligned_vmem_mock builds (build-time cfg, combinable with self-hosting allocator); Vec::push allocation on first growth", },
    Entry { path: "crates/platform/aligned-vmem/src/mock.rs", category: "alloc", site: "Vec::new()", count: 1, status: "safe", reason: "Vec::new() inside the const initializer of the CALLS RefCell (mock.rs:230) is const-evaluated and allocates nothing (no heap buffer is created); the ALLOCATION happens later at the `.push(` in record (mock.rs:337), which now has its own dedicated alloc entry below. Mock build-time cfg aligned_vmem_mock only", platforms: "cfg aligned_vmem_mock builds only; this site itself does not allocate", },
    Entry { path: "crates/platform/aligned-vmem/src/mock.rs", category: "alloc", site: ".push(", count: 1, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, now directly scanned): the ONLY `.push(` occurrence in this file is `CALLS.try_with(|c| c.borrow_mut().push(call))` at mock.rs:337 inside `record` (mock.rs:326-341), which is invoked from the GlobalAlloc path; CALLS is RefCell<Vec<Call>> (mock.rs:228-230) and this push GROWS the buffer through the INSTALLED global allocator, which may re-enter this crate (allocation on first growth). The RECORDING Cell guard prevents reentrant BorrowMutError, not allocation (its own doc, mock.rs:302-306, states combining aligned_vmem_mock with a self-hosting allocator remains unsafe). Trigger = build-time cfg aligned_vmem_mock (NOT a Cargo feature; set via RUSTFLAGS, can combine with any allocator) + mock recording reached while the consumer's global allocator is this crate", platforms: "cfg aligned_vmem_mock builds (build-time cfg, combinable with self-hosting allocator); Vec::push allocation on first growth", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: ".push(", count: 1, status: "safe", reason: "the ONLY `.push(` occurrence in this file is `b.push(call)` at numa-shim/src/lib.rs:565 inside the mock module's `record` (task #726): `b` is CallLog whose push (lib.rs:449-456) writes into fixed inline storage `buf: [Option<MockCall>; CALLS_CAP]` (lib.rs:440-447), capped at CALLS_CAP — it NEVER allocates, unlike aligned-vmem's mock.rs Vec (see that entry). Its own doc (lib.rs:555-560) documents the fixed-storage/self-deadlock history. numa_shim_mock cfg only", platforms: "mock cfg only; fixed in-place storage, no allocation", },
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/capture.rs", category: "alloc", site: ".push(", count: 1, status: "safe", reason: "`records.push(EVENTS.read(index, boundary)?);` at capture.rs:110 appends into the bench_internals advice-capture Vec, whose capacity is pre-reserved with try_reserve_exact(count) at :106-107 (count == boundary, so the loop's pushes do not reallocate); module is bench-internals-gated test/bench only, never on GA. Pre-reservation plus the boundary recheck (:113-115) bound the allocation", platforms: "test/bench builds only (bench-internals)", },
    Entry { path: "crates/platform/aligned-vmem/src/bench_internals/advice/replay/advice_replay.rs", category: "alloc", site: ".push(", count: 2, status: "safe", reason: "OCCURRENCE counts: two `.push(` occurrences in this file — `releases.push(index);` (:267, append into a bench-only replay bookkeeping Vec) and `replay.push(position, event)?;` (:373, which is NOT a Vec: it calls AdviceReplay::push (:392), a method on a struct of FIXED arrays `[Option<AdviceEvent>; CAPACITY]` / `[u64; CAPACITY]` / `[Option<u64>; CAPACITY]` (:13-20) that writes slots in place and never allocates). Both sites are bench-internals-gated test/bench only, never on GA", platforms: "test/bench builds only (bench-internals)", },
    Entry { path: "crates/core/sefer-segment/src/segment/segment_route/directory/route_directory.rs", category: "alloc", site: ".push(", count: 1, status: "safe", reason: "the ONLY `.push(` occurrence in this file is `retired.push(SpareBlock::from_raw(block));` at route_directory.rs:455 inside `retire` — but `Retired` is NOT a Vec: it is a fixed `[Option<SpareBlock>; 2]` inline array (route_directory.rs:288-299) and its `push` writes slot 0/1 in place, never allocating (matching the file's \"released after the lock / no dealloc under the lock\" design comment at :287). The other System.alloc entries in this file cover the real allocations", platforms: "linux, windows, macos; fixed in-place storage, no allocation", },
    Entry { path: "crates/platform/aligned-vmem/src/os/miri.rs", category: "alloc", site: "System.alloc", count: 1, status: "safe", reason: "miri-only OS shim passthrough to System; miri builds only", platforms: "miri builds only", }, // ---- numa-shim (Linux GA reservation path; mock module test-only) ----
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "Os(std::io::Error)", count: 1, status: "safe", reason: "error variant type reference (ReserveNumaError::Os); no allocation at this line (audit row 29)", platforms: "linux (numa-aware path)", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "tls", site: "thread_local!", count: 1, status: "safe", reason: "mock-module CALLS/POLICY_FAILURE_SLOT TLS with fixed storage (task #726); numa_shim_mock cfg only (audit row 28)", platforms: "mock cfg only", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "RefCell<Option<(u32, std::io::Error)>>", count: 1, status: "safe", reason: "type-only reference in the fixed-storage numa_shim_mock TLS declaration `pub(crate) static POLICY_FAILURE_SLOT: RefCell<Option<(u32, std::io::Error)>>` at numa-shim/src/lib.rs:424 (const-init None RefCell, no value construction, no runtime allocation, audit row 28); exact snippet covers the line's single `std::io` occurrence (numa_shim_mock conditional, not test-only: compiles in every numa_shim_mock cfg build)", platforms: "mock cfg only", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: ".collect()", count: 1, status: "safe", reason: "mock-module drain of CALLS; allocates the returned Vec via the global allocator, but drain is a test/consumer-facing API outside the allocator call chain (record uses fixed in-place [Option<MockCall>; 256] storage and never allocates — verified CallLog, numa-shim/src/lib.rs:443-460); numa_shim_mock cfg only (audit row 30)", platforms: "mock cfg only; allocation at drain() call time, never inside record", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "pub fn set_policy_failure(node: u32, err: std::io::Error)", count: 1, status: "safe", reason: "mock-module signature; type reference only (audit row 28)", platforms: "mock cfg only", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "-> Option<std::io::Error>", count: 1, status: "safe", reason: "type-only reference in the numa_shim_mock accessor return signature `pub(crate) fn take_policy_failure_for(node: u32) -> Option<std::io::Error>` at numa-shim/src/lib.rs:535 — no value construction or allocation at this type-only occurrence (audit row 28); exact snippet covers the line's single `std::io` occurrence (numa_shim_mock conditional, not test-only: compiles in every numa_shim_mock cfg build)", platforms: "mock cfg only", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "ReserveNumaError::Os(std::io::Error::from(e))", count: 2, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected): OCCURRENCES at numa-shim/src/lib.rs:897 (mock branch of reserve_preferred_on_node, cfg numa_shim_mock) and :1442 (Linux native impl, feature = \"vmem-integration\"; invalid-argument rejected at :1439-1441 before conversion). std::io::Error::from(e) here converts a VmemError through aligned-vmem error.rs:201-222, whose non-raw_os_error branches box the payload through the global allocator. Allocator-reachable in this workspace: small alloc_core_small/reserve.rs:187/:197 and large alloc_core_large.rs:572/574/:588/590 numa-aware callers (native Linux x86-64/aarch64, valid node != NO_NODE, node < 64; reserve_biased_on_node routes through the same method; alloc-core Cargo.toml numa-aware enables numa-shim with vmem-integration). On a non-invalid error with no OS code the payload is boxed via Error::other(e) at error.rs:221", platforms: "linux native x86-64/aarch64 (feature numa-aware/vmem-integration, valid node != NO_NODE, node < 64) and numa_shim_mock builds; allocation inside From::from on that error shape", },
    Entry { path: "crates/platform/numa-shim/src/eintr.rs", category: "alloc", site: "pub fn should_retry_eintr(err: &std::io::Error", count: 1, status: "safe", reason: "EINTR retry helper signature; type reference only (audit row 29)", platforms: "linux (numa-aware path)", },
    Entry { path: "crates/platform/numa-shim/src/eintr.rs", category: "alloc", site: "err.kind() == std::io::ErrorKind::Interrupted", count: 1, status: "safe", reason: "kind comparison, no allocation (audit row 29)", platforms: "linux (numa-aware path)", },
    Entry { path: "crates/platform/numa-shim/src/refusal_latch.rs", category: "alloc", site: "-> Option<std::io::Error>", count: 1, status: "safe", reason: "return type of the remembered mbind refusal (task #680); no construction at this occurrence", platforms: "linux x86-64/aarch64 (feature vmem-integration) and numa_shim_mock builds", },
    Entry { path: "crates/platform/numa-shim/src/refusal_latch.rs", category: "alloc", site: "std::io::Error::from_raw_os_error(code)", count: 1, status: "safe", reason: "raw-OS-error repr (no payload box), no allocation", platforms: "linux x86-64/aarch64 (feature vmem-integration) and numa_shim_mock builds", },
    Entry { path: "crates/platform/numa-shim/src/refusal_latch.rs", category: "alloc", site: "pub(crate) fn note(err: std::io::Error) -> std::io::Error", count: 2, status: "safe", reason: "OCCURRENCE counts: parameter and return types; the error is passed through unchanged, nothing is allocated", platforms: "linux x86-64/aarch64 (feature vmem-integration) and numa_shim_mock builds", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "let err = std::io::Error::last_os_error();", count: 5, status: "safe", reason: "raw OS errno fetch at five syscall sites; no allocation (audit row 29)", platforms: "linux (GA reservation error path)", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "alloc", site: "ReserveNumaError::Os(std::io::Error::other(", count: 1, status: "known-risk", reason: "CONDITIONAL KNOWN-RISK (Phase B audit, final-review corrected): the ONLY occurrence is at numa-shim/src/lib.rs:2170 inside the NATIVE Windows reserve_aligned_numa (feature = \"vmem-integration\"), NOT the numa_shim_mock module. Allocator-reachable from native Windows small/large numa-aware allocation through the same reserve_aligned_on_node path with node != NO_NODE and vmem-integration enabled. It allocates (io::Error::other boxes the message payload through the global allocator) exactly when the Win32 MEM_COMMIT result is NON-NULL and committed.cast::<u8>() != base (requested aligned commit base at :2109, VirtualAllocExNuma commit call :2125-2135, comparison :2165, task #1304 fail-closed check :2165-2173); a NULL commit failure takes the last_os_error path and does NOT reach this branch. Expected never to fire on a healthy kernel, but it is a real syscall-path allocation on the Windows reservation error path, not a mock-only site", platforms: "windows (feature vmem-integration, numa-aware small/large path, node != NO_NODE); allocation only on the non-null unexpected-base contract violation", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "once", site: "static TOPOLOGY: std::sync::OnceLock<crate::cpumap::ReverseIndex>", count: 1, status: "safe", reason: "decl occurrence only; Linux NUMA topology cache; get_or_init scans sysfs into fixed [0u8; N] stack buffers (no heap); once machinery allocation-free; documented small-stack caveat (audit row 27)", platforms: "linux (numa-aware); macos/windows: no sysfs, topology empty, no NUMA path", },
    Entry { path: "crates/platform/numa-shim/src/lib.rs", category: "once", site: "std::sync::OnceLock::new()", count: 1, status: "safe", reason: "initializer occurrence on the TOPOLOGY decl line (:1557), exact-snippet covered; bare Once excluded by identifier boundary; const-style init, no allocation (audit row 27)", platforms: "linux (numa-aware); macos/windows: no sysfs, topology empty, no NUMA path", },
];

#[derive(Clone, Debug, PartialEq, Eq)]
struct Hit {
    path: String,
    /// 1-based source line of the occurrence.
    line: usize,
    /// Byte range [start, end) of the matched occurrence within the FULL
    /// (untrimmed) line below; occurrence identity is exact.
    start: usize,
    end: usize,
    category: &'static str,
    /// The specific alternate pattern that produced this occurrence.
    pattern: &'static str,
    /// The FULL untrimmed source line containing the occurrence.
    text: String,
}

/// Strip comments (// and nesting /* */, which Rust allows) and string/char
/// literal BODIES from Rust source so only executable code is scanned.
/// String content is replaced by bare quotes; raw strings r"..." / r#"..."#
/// are honored.
fn strip_comments_and_strings(src: &str) -> String {
    let chars: Vec<char> = src.chars().collect();
    let n = chars.len();
    let mut out = String::with_capacity(n);
    #[derive(PartialEq, Clone, Copy)]
    enum Mode {
        Code,
        LineComment,
        BlockComment,
        Str,
        CharLit,
        Raw(usize),
    }
    let mut mode = Mode::Code;
    let mut block_depth = 0usize;
    let mut i = 0usize;
    let two = |i: usize, chars: &[char]| -> String {
        chars.get(i..i + 2).unwrap_or(&[]).iter().collect()
    };
    while i < n {
        let c = chars[i];
        match mode {
            Mode::Code => {
                if two(i, &chars) == "//" {
                    mode = Mode::LineComment;
                    i += 2;
                } else if two(i, &chars) == "/*" {
                    mode = Mode::BlockComment;
                    block_depth = 1;
                    i += 2;
                } else if c == 'r' && chars.get(i + 1) == Some(&'"') {
                    mode = Mode::Str;
                    out.push('"');
                    i += 2;
                } else if c == 'r' && chars.get(i + 1) == Some(&'#') {
                    let mut h = 1usize;
                    let mut j = i + 1;
                    while chars.get(j) == Some(&'#') {
                        h += 1;
                        j += 1;
                    }
                    if chars.get(j) == Some(&'"') {
                        mode = Mode::Raw(h);
                        out.push('"');
                        i = j + 1;
                    } else {
                        out.push(c);
                        i += 1;
                    }
                } else if c == '"' {
                    mode = Mode::Str;
                    out.push('"');
                    i += 1;
                } else if c == '\'' {
                    // lifetime (or char literal)
                    let is_char = chars.get(i + 1) == Some(&'\\')
                        || (chars.get(i + 2) == Some(&'\'') && chars.get(i + 1) != Some(&'\\'));
                    if is_char {
                        mode = Mode::CharLit;
                        i += 1;
                    } else {
                        out.push(c);
                        i += 1;
                    }
                } else {
                    out.push(c);
                    i += 1;
                }
            }
            Mode::LineComment => {
                if c == '\n' {
                    mode = Mode::Code;
                    out.push('\n');
                }
                i += 1;
            }
            Mode::BlockComment => {
                // Rust block comments nest: track depth so an inner "/*"
                // inside a comment does not let an early "*/" close the
                // outer comment and leak its remainder as code.
                if two(i, &chars) == "/*" {
                    block_depth += 1;
                    i += 2;
                } else if two(i, &chars) == "*/" {
                    block_depth -= 1;
                    if block_depth == 0 {
                        mode = Mode::Code;
                    }
                    i += 2;
                } else {
                    if c == '\n' {
                        out.push('\n');
                    }
                    i += 1;
                }
            }
            Mode::Str => {
                if c == '\\' {
                    i += 2;
                } else {
                    if c == '"' {
                        mode = Mode::Code;
                        out.push('"');
                    }
                    i += 1;
                }
            }
            Mode::CharLit => {
                if c == '\\' {
                    i += 2;
                } else {
                    if c == '\'' {
                        mode = Mode::Code;
                    }
                    i += 1;
                }
            }
            Mode::Raw(h) => {
                let term: String = std::iter::once('"')
                    .chain(std::iter::repeat_n('#', h))
                    .collect();
                let term_chars: Vec<char> = term.chars().collect();
                let matches =
                    i + term_chars.len() <= n && chars[i..i + term_chars.len()] == term_chars[..];
                if matches {
                    mode = Mode::Code;
                    out.push('"');
                    i += term_chars.len();
                } else {
                    if c == '\n' {
                        out.push('\n');
                    }
                    i += 1;
                }
            }
        }
    }
    out
}

fn is_ident_char(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

/// A pattern made only of identifier characters (e.g. `Mutex`, `Once`) is
/// matched with identifier boundaries, so it never matches a substring of a
/// longer identifier (`Mutex` does not match inside `MutexGuard`; the
/// standalone `Once` does not match inside `OnceLock`). Patterns containing
/// punctuation (`.lock()`, `thread::`, `System.alloc`) keep plain substring
/// semantics.
fn is_pure_ident_pattern(pat: &str) -> bool {
    !pat.is_empty() && pat.chars().all(is_ident_char)
}

/// All distinct occurrences of `pat` in `line` as (start, end) byte ranges,
/// non-overlapping per pattern. Pure-identifier patterns additionally
/// require that neither neighbor character is an identifier character.
fn pattern_occurrences(line: &str, pat: &str) -> Vec<(usize, usize)> {
    let mut ranges: Vec<(usize, usize)> = Vec::new();
    let bytes = line.as_bytes();
    let mut start = 0usize;
    while let Some(pos) = line[start..].find(pat) {
        let s = start + pos;
        let e = s + pat.len();
        let mut ok = true;
        if is_pure_ident_pattern(pat) {
            if s > 0 && is_ident_char(bytes[s - 1] as char) {
                ok = false;
            }
            if e < bytes.len() && is_ident_char(bytes[e] as char) {
                ok = false;
            }
        }
        if ok {
            ranges.push((s, e));
        }
        // advance at least one byte, then to the next char boundary
        start = s + 1;
        while start < line.len() && !line.is_char_boundary(start) {
            start += 1;
        }
    }
    ranges
}

/// Scan already-stripped source text. Every distinct non-overlapping pattern
/// occurrence is its own hit (same-pattern matches on one line each count),
/// and alternate patterns whose ranges overlap the same text collapse to one
/// hit, so occurrence identity is exact (line + byte range).
fn scan_stripped_text(rel_path: &str, stripped: &str) -> Vec<Hit> {
    let mut hits = Vec::new();
    for (idx, line) in stripped.split('\n').enumerate() {
        for (category, pats) in PATTERNS {
            let mut ranges: Vec<(usize, usize, &str)> = pats
                .iter()
                .flat_map(|p| {
                    pattern_occurrences(line, p)
                        .into_iter()
                        .map(move |(s, e)| (s, e, *p))
                })
                .collect();
            ranges.sort_unstable();
            let mut accepted: Vec<(usize, usize, &str)> = Vec::new();
            for r in ranges {
                if accepted
                    .last()
                    .is_some_and(|last: &(usize, usize, &str)| r.0 < last.1)
                {
                    // overlaps an already-accepted alternate for the same text
                    continue;
                }
                accepted.push(r);
            }
            for (s, e, pat) in accepted {
                hits.push(Hit {
                    path: rel_path.to_string(),
                    line: idx + 1,
                    start: s,
                    end: e,
                    category,
                    pattern: pat,
                    text: line.to_string(), // full untrimmed line
                });
            }
        }
    }
    hits
}

fn scan_text(rel_path: &str, src: &str) -> Vec<Hit> {
    scan_stripped_text(rel_path, &strip_comments_and_strings(src))
}

fn walk_rs_files(dir: &Path, acc: &mut Vec<PathBuf>) {
    if let Ok(entries) = fs::read_dir(dir) {
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_dir() {
                walk_rs_files(&p, acc);
            } else if p.extension().and_then(|e| e.to_str()) == Some("rs") {
                acc.push(p);
            }
        }
    }
}

/// SNIPPET-TO-OCCURRENCE COVERAGE: true only if some byte range of `site`
/// found on the hit's full line covers the hit's ENTIRE occurrence range.
/// A hit whose token lies outside every snippet range on its line is not
/// consumed, even though the line "contains" the snippet text.
fn site_covers(hit: &Hit, site: &str) -> bool {
    let mut start = 0usize;
    while let Some(pos) = hit.text[start..].find(site) {
        let s = start + pos;
        let e = s + site.len();
        if s <= hit.start && hit.end <= e {
            return true;
        }
        start = s + 1;
    }
    false
}

/// Attempt to consume every hit against the allowlist; returns the hits no
/// entry matched (unreviewed new primitive / call site) and the entries never
/// consumed (stale allowlist; e.g. a fixed-and-removed site must be removed
/// from the allowlist by the fixing change).
fn check_hits(hits: &[Hit], allowlist: &[Entry]) -> (Vec<Hit>, Vec<String>) {
    let mut remaining: Vec<(usize, u32)> = allowlist
        .iter()
        .enumerate()
        .map(|(i, e)| (i, e.count))
        .collect();
    let mut unmatched = Vec::new();
    for hit in hits {
        let found = remaining.iter_mut().find(|(i, count)| {
            *count > 0
                && allowlist[*i].path == hit.path
                && allowlist[*i].category == hit.category
                && site_covers(hit, allowlist[*i].site)
        });
        match found {
            Some((_, count)) => *count -= 1,
            None => unmatched.push(hit.clone()),
        }
    }
    let stale = remaining
        .iter()
        .filter(|(_, count)| *count > 0)
        .map(|(i, count)| {
            let e = &allowlist[*i];
            format!(
                "stale allowlist entry ({} left): {} [{}] {} — {} — reason: {} — platforms: {}",
                count, e.path, e.category, e.site, e.status, e.reason, e.platforms
            )
        })
        .collect();
    (unmatched, stale)
}

/// Core test: scan the ACTUAL checkout. Fails on any unallowlisted primitive
/// or call site anywhere in the scanned allocator-reachable roots (including new sites inside
/// already-allowlisted files, because entries bind a fixed count to a specific code-site snippet).
#[test]
fn allocator_reachable_source_has_no_unreviewed_std_lock_or_alloc_site() {
    let root = repo_root();
    let mut files = Vec::new();
    for r in SCAN_ROOTS {
        let dir = root.join(r);
        assert!(dir.is_dir(), "audited scan root missing from checkout: {r}");
        walk_rs_files(&dir, &mut files);
    }
    assert!(
        files.len() > 200,
        "suspiciously few scanned files: {}",
        files.len()
    );

    let mut hits = Vec::new();
    for f in &files {
        let rel = f
            .strip_prefix(&root)
            .expect("scan root under repo root")
            .to_string_lossy()
            .replace('\\', "/");
        let src = fs::read_to_string(f).unwrap_or_else(|e| panic!("read {rel}: {e}"));
        hits.extend(scan_text(&rel, &src));
    }
    assert!(
        hits.len() > 50,
        "suspiciously few scanner hits; scanner may be broken: {}",
        hits.len()
    );

    let (unmatched, stale) = check_hits(&hits, ALLOWLIST);
    for h in &unmatched {
        eprintln!(
            "UNREVIEWED SITE {} [{}] at {}:{}:{} (pattern `{}`) — new std lock/once/tls/thread/allocation-capable call site not covered by the reviewed allowlist; review it (platform reachability + allocation behavior) and add an exact entry (path + site + category + count + reason + platforms)",
            h.category, h.path, h.line, h.start + 1, h.pattern, h.text
        );
    }
    for s in &stale {
        eprintln!("{s}");
    }
    assert!(
        unmatched.is_empty() && stale.is_empty(),
        "source-scan guard tripped: {} unreviewed site(s), {} stale allowlist entrie(s) (see stderr)",
        unmatched.len(),
        stale.len()
    );
    // Regression counterfactual for the `.push(` alloc pattern (Phase B coverage gap): the
    // allocator-reachable Vec::push at aligned-vmem mock.rs:337 (CALLS.try_with(|c|
    // c.borrow_mut().push(call))) MUST be produced as its own alloc hit and consumed by its
    // dedicated known-risk allowlist entry. If the pattern or that entry regresses, this fires.
    let mock_push = hits.iter().find(|h| {
        h.path == "crates/platform/aligned-vmem/src/mock.rs"
            && h.category == "alloc"
            && h.pattern == ".push("
            && h.line == 337
    });
    assert!(
        mock_push.is_some(),
        "the allocator-reachable Vec::push(call) at aligned-vmem mock.rs:337 must be a scanned alloc hit under the .push( pattern"
    );
}

/// Negative control / regression counterfactual (explicit): synthetic
/// allocator-style source with an UNREVIEWED std Mutex static, an
/// UNREVIEWED lock() call site, a heap-allocating Vec::with_capacity, and an
/// UNREVIEWED `.push(` call (the Phase-B coverage-gap pattern) is
/// fed through the SAME scanner + checker helpers. All of them must be flagged
/// — proving the real-checkout test above FAILS if an unallowlisted Mutex or
/// allocating call is introduced into any scanned allocator source file
/// (e.g. in an already-allowlisted file, whose entries would not match the
/// new site).
#[rustfmt::skip]
#[test]
fn negative_control_unreviewed_lock_and_alloc_are_flagged() {
    let synthetic = concat!(
        "static UNREVIEWED: std::sync::Mutex<u8> = std::sync::Mutex::new(0);\n",
        "// a comment mentioning Mutex and Vec::new must NOT be scanned\n",
        "/* outer /* nested */ FAKE: std::sync::Mutex<u8> */\n",
        "fn f() {\n",
        "    let mut v: Vec<u8> = Vec::with_capacity(8);\n",
        "    v.push(1u8);\n",
        "    let _ = UNREVIEWED.lock();\n",
        "}\n",
    );
    let hits = scan_text("synthetic.rs", synthetic);
    let categories: Vec<&str> = hits.iter().map(|h| h.category).collect();
    assert!(categories.contains(&"lock"), "negative control failed: unreviewed std::sync::Mutex static not flagged");
    assert!(categories.contains(&"lockcall"), "negative control failed: unreviewed .lock() call site not flagged");
    assert!(categories.contains(&"alloc"), "negative control failed: unreviewed allocating Vec::with_capacity not flagged");
    // The comment-only Mutex/Vec mention must not have produced a text hit.
    assert!(hits.iter().all(|h| !h.text.contains("comment")), "noise resistance broken: a comment-only hit leaked into the scan");
    // The fake Mutex inside a NESTED block comment must also be ignored: the stripper tracks /* */
    // nesting depth, so the inner "*/" (depth 2 -> 1) must not close the OUTER comment and leak its
    // remainder (including the tracked FAKE trigger placed after the inner */ and before the outer
    // */) as scannable code.
    assert!(hits.iter().all(|h| !h.text.contains("FAKE")), "nesting broken: a fake Mutex inside a nested block comment leaked into the scan");
    // OCCURRENCE check: the synthetic decl line holds TWO distinct Mutex occurrences (decl +
    // initializer) — both must hit, with distinct columns.
    let lock_hits: Vec<&Hit> = hits.iter().filter(|h| h.category == "lock").collect();
    assert_eq!(lock_hits.len(), 2, "the decl line must yield two distinct Mutex occurrences (decl + Mutex::new)");
    assert_ne!(lock_hits[0].start, lock_hits[1].start, "the two same-line occurrences must be distinguishable by byte offset");
    assert_eq!(hits.iter().filter(|h| h.category == "lockcall").count(), 1, "the unreviewed .lock() call site must produce exactly one lockcall hit");
    assert_eq!(hits.iter().filter(|h| h.category == "alloc").count(), 2, "alloc hits: one Vec:: (with_capacity) occurrence plus one .push( call — the new .push( pattern must fire");
    assert!(hits.iter().any(|h| h.category == "alloc" && h.pattern == ".push(" && h.text.contains("v.push(1u8)")), "negative control: the unreviewed .push( call must be flagged by the .push( pattern");
    // The nested-comment fake token must not have produced a hit (see below), and the real
    // executable synthetic sites FAIL the empty allowlist: total unmatched = 2 lock + 1 lockcall +
    // 2 alloc = 5.
    let (unmatched, stale) = check_hits(&hits, &[]);
    assert!(stale.is_empty(), "empty synthetic allowlist unexpectedly stale: {stale:?}");
    assert_eq!(unmatched.len(), 5, "regression counterfactual broken: the checker FAILED to flag the unreviewed synthetic sites (a real unallowlisted Mutex/allocation introduced into a scanned allocator source file would then pass unnoticed); flagged: {unmatched:?}");
    // MATERIAL check_hits failure, site-exact: the DETECTED EXECUTABLE lock and allocation sites
    // must each be among the unmatched hits (i.e. check_hits reports them as unreviewed, exactly
    // what a real regression tripping the core test produces), by their own text — not merely by
    // category. The nested fake/comment-only Mutex mentions produce no hits at all and are
    // therefore silently ignored by check_hits.
    assert!(unmatched.iter().filter(|h| h.category == "lock").count() == 2 && unmatched.iter().filter(|h| h.category == "lock").all(|h| h.text.contains("std::sync::Mutex<u8>") && h.text.contains("std::sync::Mutex::new(0)")), "negative control: BOTH executable unreviewed Mutex occurrences (decl + initializer) must be unmatched; got {unmatched:?}");
    assert!(unmatched.iter().any(|h| h.category == "lock" && h.pattern == "Mutex" && h.text.contains("std::sync::Mutex<u8>")), "negative control: the executable unreviewed Mutex static declaration must itself be unmatched; got {unmatched:?}");
    assert!(unmatched.iter().any(|h| h.category == "lockcall" && h.text.contains("UNREVIEWED.lock()")), "negative control: the executable unreviewed .lock() call site must itself be unmatched; got {unmatched:?}");
    assert_eq!(unmatched.iter().filter(|h| h.category == "alloc").count(), 2, "both synthetic alloc occurrences (Vec::with_capacity + .push() must be unmatched");
    assert!(unmatched.iter().any(|h| h.category == "alloc" && h.text.contains("Vec::with_capacity(8)")), "negative control: the executable allocating call must itself be unmatched; got {unmatched:?}");
    assert!(unmatched.iter().any(|h| h.category == "alloc" && h.pattern == ".push(" && h.text.contains("v.push(1u8)")), "negative control: the executable unreviewed .push( call must itself be unmatched; got {unmatched:?}");
}

/// Occurrence-identity control: a SECOND same-pattern occurrence on ONE line
/// is its own hit and trips the fixed-count checker (count 1 covers only the
/// first occurrence; the second stays unmatched).
#[rustfmt::skip]
#[test]
fn second_same_pattern_occurrence_on_one_line_trips_counts() {
    let src = "fn f() { let a = SPANS.lock(); let b = SPANS.lock(); }\n";
    let hits = scan_text("synthetic_double_lock.rs", src);
    let lc: Vec<&Hit> = hits.iter().filter(|h| h.category == "lockcall").collect();
    assert_eq!(lc.len(), 2, "two SPANS.lock() occurrences on one line must both produce lockcall hits");
    assert_ne!(lc[0].start, lc[1].start, "occurrence byte offsets must differ");
    let entry = Entry {
        path: "synthetic_double_lock.rs",
        category: "lockcall",
        site: "SPANS.lock()",
        count: 1,
        status: "safe",
        reason: "synthetic control: a single-occurrence allowance must not cover a second same-line occurrence",
        platforms: "n/a (synthetic control)",
    };
    let (unmatched, stale) = check_hits(&hits, &[entry]);
    assert!(stale.is_empty(), "count 1 fully consumed: nothing stale");
    assert_eq!(unmatched.len(), 1, "the second same-line occurrence must remain unmatched (counts trip)");
    assert_eq!(unmatched[0].start, lc[1].start, "the unmatched occurrence must be the SECOND one on the line");
}

/// Standalone-Once identifier-boundary control: a grouped
/// `use std::sync::{Arc, Once};` import must produce an `once` hit, and the
/// bare `Once` pattern must never match inside `OnceLock`.
#[rustfmt::skip]
#[test]
fn once_grouped_import_hits_and_never_matches_inside_oncelock() {
    let grouped = "use std::sync::{Arc, Once};\n";
    let hits = scan_text("synthetic_once_grouped.rs", grouped);
    let once_hits: Vec<&Hit> = hits.iter().filter(|h| h.category == "once").collect();
    assert_eq!(once_hits.len(), 1, "grouped `use std::sync::{{Arc, Once}};` must produce exactly one `once` hit");
    assert_eq!(once_hits[0].pattern, "Once");

    let src = concat!(
        "use std::sync::OnceLock;\n",
        "static G: OnceLock<u8> = OnceLock::new();\n",
        "let o: Option<Once> = None;\n",
    );
    let hits = scan_text("synthetic_once_boundaries.rs", src);
    let once_hits: Vec<&Hit> = hits.iter().filter(|h| h.category == "once").collect();
    // line 1: OnceLock; line 2: OnceLock + OnceLock::new (2 occurrences); line 3: bare Once.
    // Total 4 — and NOT 5 (Once inside OnceLock must not match).
    assert_eq!(once_hits.len(), 4, "OnceLock occurrences must count, but bare `Once` must not match inside `OnceLock`: {once_hits:?}");
    assert!(
        once_hits.iter().all(|h| h.pattern == if h.line == 3 { "Once" } else { "OnceLock" }),
        "occurrence patterns must distinguish bare Once (line 3) from OnceLock: {once_hits:?}"
    );
    let (unmatched, stale) = check_hits(&hits, &[]);
    assert!(stale.is_empty());
    assert_eq!(unmatched.len(), 4, "all synthetic once hits must be unmatched");
}

/// Extract the brace-balanced body of `fn <fn_name>` from already-stripped
/// source (comments/strings removed first, so braces are trustworthy).
fn function_body(stripped: &str, fn_name: &str) -> Option<String> {
    let marker = format!("fn {fn_name}");
    let start = stripped.find(&marker)?;
    let open = stripped[start..].find('{')? + start;
    let bytes = stripped.as_bytes();
    let mut depth = 0usize;
    let mut end = bytes.len();
    for (i, &b) in bytes[open..].iter().enumerate() {
        match b {
            b'{' => depth += 1,
            b'}' => {
                depth -= 1;
                if depth == 0 {
                    end = open + i + 1;
                    break;
                }
            }
            _ => {}
        }
    }
    Some(stripped[open + 1..end - 1].to_string())
}

fn count_occurrences(text: &str, pat: &str) -> usize {
    let mut n = 0usize;
    let mut start = 0usize;
    while let Some(pos) = text[start..].find(pat) {
        n += 1;
        start += pos + pat.len();
    }
    n
}

/// The EXACT reviewed gate condition, pinned as canonical text after
/// whitespace normalization (small_sidecar_backing.rs:220-224):
/// `if !SLAB_ADVICE_SUPPORTED || vm_backed_live < SLAB_FROM_SIDECAR ||
/// SLAB_ADVICE_REFUSED.load(Ordering::Relaxed) { return None; }`.
const SLAB_GATE_CONDITION: &str = "!SLAB_ADVICE_SUPPORTED || vm_backed_live < SLAB_FROM_SIDECAR || SLAB_ADVICE_REFUSED.load(Ordering::Relaxed)";

fn normalize_ws(s: &str) -> String {
    s.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// End offset of the first brace-balanced block opening at `open`.
fn brace_block_end(s: &str, open: usize) -> usize {
    let bytes = s.as_bytes();
    let mut depth = 0usize;
    for (i, &b) in bytes[open..].iter().enumerate() {
        depth += (b == b'{') as usize;
        depth -= (b == b'}') as usize;
        if depth == 0 && i > 0 {
            return open + i + 1;
        }
    }
    bytes.len()
}

/// Platform-gate check for the SPANS lock — a TEXTUAL SOURCE PIN, not a control-flow proof: it pins the reviewed
/// gate expression and analyzes no Rust semantics beyond this exact text. Requires, inside the stripped
/// brace-balanced `take_slab_span` body: (1) the whitespace-normalized condition of the first `if` equals
/// SLAB_GATE_CONDITION EXACTLY (token order or paraphrase fails), and (2) that condition's braced block contains
/// `return None;` and ends at or before the `SPANS.lock()` call.
fn slab_gate_precedes_lock(body: &str) -> bool {
    let Some(g) = body.find("if ") else {
        return false;
    };
    let Some(open) = body[g..].find('{').map(|p| g + p) else {
        return false;
    };
    if normalize_ws(&body[g + 3..open]) != SLAB_GATE_CONDITION {
        return false;
    }
    let close = brace_block_end(body, open);
    body[open..close].contains("return None;") && body[close..].find("SPANS.lock()").is_some()
}

/// Platform-gate invariant for the existing SPANS lock in `take_slab_span`. (1) The ACTUAL source parses and
/// satisfies the TEXTUAL PIN (exact reviewed condition, `return None;` in its block, before the lock). (2)
/// COUNT-PRESERVING mutation control: flipping ONLY the threshold conjunct operator `||` -> `&&` in a copy of the
/// FULL file source changes the condition text, so the pin FAILS while the lock occurrence count stays 1. (3)
/// Reorder control: moving the existing lock ABOVE the gate violates the pin's block-ends-before-lock requirement,
/// so the pin FAILS. This is a syntactic token/block-order check only — it is NOT control-flow analysis and
/// proves no semantic reachability; it establishes no property beyond text equality and block ordering.
#[rustfmt::skip]
#[test]
fn spans_lock_platform_gate_invariant_holds_and_mutations_flip_it() {
    let path = repo_root().join(
        "crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs",
    );
    let src = fs::read_to_string(&path).expect("read small_sidecar_backing.rs");
    let stripped = strip_comments_and_strings(&src);
    let body = function_body(&stripped, "take_slab_span")
        .expect("fn take_slab_span must parse from stripped source");
    let real_locks = count_occurrences(&body, "SPANS.lock()");
    assert_eq!(real_locks, 1, "expected exactly one SPANS.lock() occurrence in take_slab_span");
    assert!(
        slab_gate_precedes_lock(&body),
        "current source must satisfy the textual platform-gate pin: exact condition {} with return None; before SPANS.lock()",
        SLAB_GATE_CONDITION
    );

    // Count-preserving OPERATOR-ONLY mutation (full-file copy): the operator `||` in front of
    // `vm_backed_live < SLAB_FROM_SIDECAR` becomes `&&`; every other character stays, so the mutated
    // condition is well formed: `!SLAB_ADVICE_SUPPORTED && vm_backed_live < SLAB_FROM_SIDECAR || ...`.
    let orig = "|| vm_backed_live < SLAB_FROM_SIDECAR";
    let pos = src.find(orig).expect("threshold conjunct must exist in the file source");
    let mutant_src = format!("{}&&{}", &src[..pos], &src[pos + 2..]);
    assert!(
        normalize_ws(&mutant_src).contains("!SLAB_ADVICE_SUPPORTED && vm_backed_live < SLAB_FROM_SIDECAR ||"),
        "the mutant must be the operator-only substitution with the operand kept"
    );
    assert_eq!(
        count_occurrences(&mutant_src, orig),
        count_occurrences(&src, orig) - 1,
        "only the FIRST occurrence was substituted"
    );
    let mutant_body = function_body(&strip_comments_and_strings(&mutant_src), "take_slab_span")
        .expect("mutated copy must still parse");
    assert_eq!(
        count_occurrences(&mutant_body, "SPANS.lock()"),
        real_locks,
        "the && mutation must keep the SPANS lock occurrence count EQUAL (1)"
    );
    assert!(!slab_gate_precedes_lock(&mutant_body), "changing the reviewed condition text (|| -> &&) must FAIL the textual pin");

    // Reorder control: move the existing lock statement above the brace-balanced gate block. No lock
    // is added or removed; the condition text is untouched, but the pin's syntactic
    // block-before-lock requirement is violated, so the pin FAILS. This is a mechanical
    // token/block-order check, NOT control-flow analysis: it catches this specific relocation of
    // the lock token, nothing more.
    let g = body.find("if !SLAB_ADVICE_SUPPORTED").expect("guard `if` must exist in take_slab_span");
    let open = body[g..].find('{').expect("guard brace") + g;
    let guard_end = brace_block_end(&body, open);
    let l = body.find("let mut pool = SPANS.lock()").expect("lock statement must exist in take_slab_span");
    assert!(guard_end <= l, "the brace-balanced gate block must end before the lock statement it gates");
    let l_end = body[l..].find('\n').map(|p| l + p).unwrap_or(body.len());
    let reorder = format!("{}{}\n{}{}", &body[..g], &body[l..l_end], &body[g..l], &body[l_end..]);
    assert_eq!(count_occurrences(&reorder, "SPANS.lock()"), real_locks, "the reorder mutation must keep the lock occurrence count EQUAL");
    assert!(!slab_gate_precedes_lock(&reorder), "moving the lock token above the gate must FAIL the syntactic block-before-lock check — this is a textual/order check only, not control-flow analysis");
}

/// Occurrence-COVERAGE control for allowlist matching (final-review remediation): one exact snippet (`Mutex::new(0)`)
/// covering two same-line occurrences consumes both at count 2 (baseline passes). Replacing ONE `Mutex` token with
/// `RwLock` keeps the lock occurrence count at 2 and the surviving Mutex on the same line, but the mutated occurrence's
/// range is no longer covered by the `Mutex`-based snippet: the `RwLock` hit is UNMATCHED and one allowance slot goes
/// STALE, so check_hits FAILS. The old substring-line matcher (`hit.text.contains(site)`) would have consumed BOTH
/// hits through the unchanged `Mutex::new(0)` text and passed — that is the gap this range-coverage matcher closes.
#[rustfmt::skip]
#[test]
fn count_preserving_lock_mutation_breaks_snippet_coverage() {
    let line = "fn f() { let a = Mutex::new(0); let b = Mutex::new(0); }\n";
    let hits = scan_text("synthetic_pair.rs", line);
    let lock: Vec<&Hit> = hits.iter().filter(|h| h.category == "lock").collect();
    assert_eq!(lock.len(), 2, "two same-line Mutex::new occurrences");
    let entry = Entry {
        path: "synthetic_pair.rs",
        category: "lock",
        site: "Mutex::new(0)",
        count: 2,
        status: "safe",
        reason: "synthetic control: one snippet, two covered occurrences",
        platforms: "n/a (synthetic control)",
    };
    let (unmatched, stale) = check_hits(&hits, &[entry]);
    assert!(unmatched.is_empty() && stale.is_empty(), "baseline: one snippet covering both occurrence ranges must consume both");
    // Mutated copy: replace the FIRST `Mutex` token only (Mutex::new(0) -> RwLock::new(0)). Count
    // preserved: 1 Mutex-pattern + 1 RwLock-pattern lock hit, surviving Mutex::new(0) still on the
    // same line.
    let mpos = line.find("Mutex::new(0)").unwrap();
    let mutated = format!("{}RwLock{}", &line[..mpos], &line[mpos + 5..]);
    assert_eq!(count_occurrences(&mutated, "Mutex::new(0)"), 1, "exactly one Mutex token was replaced");
    assert!(mutated.contains("RwLock::new(0)"), "substitution occurred");
    let hits_m = scan_text("synthetic_pair.rs", &mutated);
    assert_eq!(
        hits_m.iter().filter(|h| h.category == "lock").count(),
        2,
        "lock occurrence count must remain 2 after the token swap"
    );
    let (unmatched, stale) = check_hits(&hits_m, &[entry]);
    assert_eq!(unmatched.len(), 1, "the mutated occurrence's range lies outside every Mutex snippet range: {unmatched:?}");
    assert!(unmatched[0].pattern == "RwLock", "the unmatched hit must be the new RwLock occurrence: {unmatched:?}");
    assert_eq!(stale.len(), 1, "one allowance slot must become stale under the range-coverage matcher");
}

/// Occurrence-COVERAGE control for the narrow NUMA type-reference allowances: the single reviewed `RefCell<Option<(u32,
/// std::io::Error)>>` reference is consumed by its exact snippet (baseline passes); replacing that reference by a
/// different `std::io::Error` use leaves the substituted occurrence outside every snippet range, so it is UNMATCHED and
/// the allowance goes STALE. A bare `std::io::Error` snippet would have consumed the substitute and passed.
#[rustfmt::skip]
#[test]
fn replacing_a_reviewed_io_error_reference_by_another_use_is_flagged() {
    let base = "static S: RefCell<Option<(u32, std::io::Error)>> = c;\n";
    let entry = Entry {
        path: "synthetic_io.rs",
        category: "alloc",
        site: "RefCell<Option<(u32, std::io::Error)>>",
        count: 1,
        status: "safe",
        reason: "synthetic control: one narrow snippet, one covered occurrence",
        platforms: "n/a (synthetic control)",
    };
    let hits = scan_text("synthetic_io.rs", base);
    assert!(!hits.is_empty(), "the reviewed reference must be a scan hit");
    let (unmatched, stale) = check_hits(&hits, &[entry]);
    assert!(unmatched.is_empty() && stale.is_empty(), "baseline: the narrow snippet covers every hit of the reviewed reference");
    let mutated = base.replace("RefCell<Option<(u32, std::io::Error)>>", "std::io::Error::other(x)");
    assert!(mutated.contains("std::io::Error::other(x)"), "substitution occurred");
    let hits_m = scan_text("synthetic_io.rs", &mutated);
    assert!(!hits_m.is_empty(), "the substituted use must still be a scan hit");
    let (unmatched, stale) = check_hits(&hits_m, &[entry]);
    assert_eq!(unmatched.len(), hits_m.len(), "no hit of the substituted use may be consumed by the narrow allowance: {unmatched:?}");
    assert_eq!(stale.len(), 1, "the narrow allowance must become stale");
}
