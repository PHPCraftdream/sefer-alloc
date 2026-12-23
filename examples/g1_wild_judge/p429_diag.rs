//! P429 judge integration: Large-dense lever activation + per-phase
//! alloc/write/free windows for the `large` / `large_dense` scenarios.
//!
//! Availability: compiled in every judge build, but ACTIVE only under the
//! exact diagnostic conjunction `internals` + `bench-internals` +
//! `alloc-decommit` + `large-dense-levers` AND one of the two P429
//! scenarios. Every other row gets no new keys and no phase recording.
//!
//! Counter window: the passive process-wide
//! `SeferAlloc::dbg_large_dense_counters()` snapshot
//! `(prefault_eligible_attempts, prefault_accepted_activations,
//! prefault_refusals, prefix_hits, prefix_tie_deviations,
//! dense_config_conflicts)` is read immediately BEFORE the timer and again
//! immediately AFTER the timer stops; the report carries CHECKED
//! `post - pre` deltas over `[timer start, timer stop)` only (never
//! cumulative values). A decreased counter is an anomaly and dies with
//! exit code 2 BEFORE any JSON.
//!
//! Independent verification: the SAME window also snapshots the process-wide
//! `AllocCore::dbg_p381_large_cache_hits()` counter (the confirmed
//! Large-cache-hit path of `alloc_large`; bumped exactly where the P481
//! `prefix_hits` counter is bumped while the selector is ON) before the
//! timer and again after it stops; the checked `post - pre` delta is
//! reported as `independent_p381_large_cache_hits_delta` (JSON `null` for
//! `mi` / `sys`). On `sefer_prefer_prefix` (prefix selector ON) every
//! completed Large-cache hit carries BOTH increments, so that delta must
//! equal the P481 `prefix_hits` delta exactly; any mismatch dies with exit
//! code 2.
//!
//! Instrumentation guard: `WJ_PROF` / `WJ_SPLIT` add per-operation
//! `Instant::now()` calls inside the alloc/free windows, so the active P429
//! diagnostic rows refuse either variable with exit code 2 at judge startup,
//! BEFORE `Run::new` and the timer (`guard_instrumentation`).
//!
//! Activation report: one `p429_activation` object per record. For every
//! Sefer arm it carries the arm's REQUESTED dense-handle pair (read from
//! the same config constants the arm statics pass to the allocator —
//! `arm::dense_request`), the post-run publication (`Option<bool>` pair,
//! which must be settled after the workload), the resolved pair, the five
//! P481 mechanism counter deltas plus `config_conflicts_delta`, and
//! `supported_kernel` (native Linux kernel release >= 5.14; Android is
//! explicitly NOT claimed, matching the product handle). `mi` / `sys` get
//! the strict n/a object with `applicable:false` and every other field
//! JSON `null` (never zeros).
//!
//! Phase windows: the `p429_windows` object carries `alloc` / `write` /
//! `free`, each exactly `{ns, count, bytes}`. `Run::alloc`, `touch_pages`
//! (the `large_dense` payload phase) and `Run::free` accumulate integer
//! nanoseconds plus operation counts and bytes whenever `Run.p429` is
//! installed. Exact semantics:
//! - `Run::alloc`: from immediately before the allocator dispatch through
//!   the existing first/last canary writes; the in-between `note`/assert
//!   bookkeeping is included.
//! - `large_dense` `touch_pages`: the separate payload-write phase, timed
//!   from immediately before its page-write loop through the last touched
//!   byte; one deterministic byte at each 4 KiB page, so `count` and
//!   `bytes` are both the number of touched pages (one written byte per
//!   page).
//! - `large`: has no separate payload-touch phase, so `write` is exactly
//!   zero (a nonzero write phase dies fail-closed).
//! - `Run::free`: the whole `Run::free` body, including its final
//!   `ops`/`live` bookkeeping.
//! All accumulators are closed immediately after `wall_ns`; counter
//! deltas, readbacks, kernel probing and JSON assembly happen outside the
//! timed region.
//!
//! Honest scope limit: the landed P481 counters do NOT expose populate-write
//! byte counts (only eligible attempts / accepted activations / refusals),
//! so this module reports the six available P481 values and never
//! fabricates a byte count.

use std::time::Instant;

use super::Arm;

/// Exact diagnostic-build conjunction (the P481 counter + readback APIs).
const P429_BUILD: bool = cfg!(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
));

/// The P429 scenarios (dense treatment + sparse control).
pub(super) fn active(scenario: &str) -> bool {
    P429_BUILD && matches!(scenario, "large" | "large_dense")
}

/// Fail-closed startup guard for the ACTIVE P429 diagnostic rows: `WJ_PROF`
/// and `WJ_SPLIT` install per-operation/per-op-pair `Instant::now()` calls
/// inside `Run::alloc` / `Run::free`, i.e. exactly inside the measured
/// alloc/free windows, so a row that carries either variable cannot report
/// honest phase numbers. Both are refused with exit code 2 BEFORE `Run::new`
/// and the timer — present-but-empty counts as present (`var_os`).
/// Non-P429 rows keep their unchanged behavior (they never call this guard
/// with an active scenario). Compiled in every build; `active` is a `cfg!`
/// value, so only the exact diagnostic conjunction can trip it.
pub(super) fn guard_instrumentation(scenario: &str) {
    if !active(scenario) {
        return;
    }
    for var in ["WJ_PROF", "WJ_SPLIT"] {
        if std::env::var_os(var).is_some() {
            super::thp_die(&format!(
                "P429 diagnostic: {var} must be unset on the {scenario} scenario (its per-op timers instrument the alloc/free windows)"
            ));
        }
    }
}

/// Pre-timer state: P481 counter baseline, the independent P381 Large-cache
/// hit baseline plus the resolved kernel support fact. `kernel` is `None`
/// for the non-Sefer parity arms, which are not activation-oracle subjects.
/// Fields are read only in the diagnostic-build conjunction; the type must
/// exist in every build so the `enabled.rs` call sites stay cfg-free.
#[allow(dead_code)]
pub(super) struct Pre {
    counters: [u64; 6],
    large_cache_hits: u64,
    kernel: Option<bool>,
}

/// Per-phase accumulators installed in `Run` only while the diagnostic is
/// active. The `Run.p429` field and every call site that reads it
/// (`Run::alloc`/`Run::free`, `touch_pages`) are compiled only under the
/// diagnostic-build conjunction; the type itself stays declared in every
/// build so the `enabled.rs`/`finish` signatures stay cfg-free.
#[allow(dead_code)]
pub(super) struct Phases {
    alloc_ns: u64,
    alloc_count: u64,
    alloc_bytes: u64,
    write_ns: u64,
    write_count: u64,
    write_bytes: u64,
    free_ns: u64,
    free_count: u64,
    free_bytes: u64,
}

/// The recorder methods are reached only from the diagnostic-gated hooks,
/// so they are dead outside that build.
#[allow(dead_code)]
impl Phases {
    pub(super) fn new() -> Self {
        Self {
            alloc_ns: 0,
            alloc_count: 0,
            alloc_bytes: 0,
            write_ns: 0,
            write_count: 0,
            write_bytes: 0,
            free_ns: 0,
            free_count: 0,
            free_bytes: 0,
        }
    }

    /// `Run::alloc`: allocator call + the existing canary writes (see the
    /// module docs for the exact boundaries).
    pub(super) fn note_alloc(&mut self, start: Instant, size: usize) {
        self.alloc_ns = self.alloc_ns.saturating_add(ns(start));
        self.alloc_count += 1;
        self.alloc_bytes = self.alloc_bytes.saturating_add(size as u64);
    }

    /// The whole `Run::free` body.
    pub(super) fn note_free(&mut self, start: Instant, size: usize) {
        self.free_ns = self.free_ns.saturating_add(ns(start));
        self.free_count += 1;
        self.free_bytes = self.free_bytes.saturating_add(size as u64);
    }

    /// `touch_pages`: `pages` one-byte deterministic page writes.
    pub(super) fn note_write(&mut self, start: Instant, pages: u64) {
        self.write_ns = self.write_ns.saturating_add(ns(start));
        self.write_count = self.write_count.saturating_add(pages);
        self.write_bytes = self.write_bytes.saturating_add(pages);
    }

    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    ))]
    fn json(&self) -> String {
        format!(
            "{{\"alloc\":{{\"ns\":{},\"count\":{},\"bytes\":{}}},\"write\":{{\"ns\":{},\"count\":{},\"bytes\":{}}},\"free\":{{\"ns\":{},\"count\":{},\"bytes\":{}}}}}",
            self.alloc_ns,
            self.alloc_count,
            self.alloc_bytes,
            self.write_ns,
            self.write_count,
            self.write_bytes,
            self.free_ns,
            self.free_count,
            self.free_bytes
        )
    }
}

#[allow(dead_code)]
fn ns(start: Instant) -> u64 {
    start.elapsed().as_nanos() as u64
}

/// Installed in `Run` immediately before the timer; `None` (and therefore
/// no recording) on every non-P429 row. Reached only through the
/// diagnostic-gated `Run::set_p429`, so it is dead outside that build.
#[allow(dead_code)]
pub(super) fn phases(scenario: &str) -> Option<Phases> {
    active(scenario).then(Phases::new)
}

/// Snapshot the P481 baselines immediately before the timer. Also resolves
/// `supported_kernel` BEFORE the timed region (a Linux `/proc` read is
/// diagnostic work and must not be charged to `wall_ns`). On Linux an
/// unreadable/unparseable kernel release is an impossible report state and
/// dies with exit code 2 before the workload/JSON.
pub(super) fn begin(scenario: &str, arm: Arm) -> Option<Pre> {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit",
        feature = "large-dense-levers"
    ))]
    {
        if active(scenario) {
            let kernel = if requested(arm).is_some() {
                Some(match kernel_support() {
                    Ok(v) => v,
                    Err(e) => super::thp_die(&e),
                })
            } else {
                None
            };
            let c = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
            let large_cache_hits = sefer_alloc::AllocCore::dbg_p381_large_cache_hits();
            return Some(Pre {
                counters: [c.0, c.1, c.2, c.3, c.4, c.5],
                large_cache_hits,
                kernel,
            });
        }
    }
    let _ = (scenario, arm);
    None
}

/// The appended diagnostic suffix. Empty on every non-P429 row, so clean
/// builds and other scenarios keep byte-identical JSON.
pub(super) struct Report {
    suffix: String,
}

impl Report {
    pub(super) fn suffix(&self) -> &str {
        &self.suffix
    }
}

/// Close the P429 windows immediately after `wall_ns`: checked P481
/// deltas, publication/resolved readbacks, requested-vs-resolved and
/// phase-accounting validation. Any underflow or impossible state dies
/// with exit code 2 BEFORE JSON assembly.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>, phases: Option<Phases>) -> Report {
    if !active(scenario) {
        return Report {
            suffix: String::new(),
        };
    }
    let pre = match pre {
        Some(p) => p,
        None => super::thp_die("P429 diagnostic: missing pre-timer counter snapshot"),
    };
    let phases = match phases {
        Some(p) => p,
        None => super::thp_die("P429 diagnostic: missing per-phase accumulators"),
    };
    let post = sefer_alloc::SeferAlloc::dbg_large_dense_counters();
    let delta = checked_delta(
        [post.0, post.1, post.2, post.3, post.4, post.5],
        pre.counters,
    );
    // Independent cache-hit verification over the SAME window: the P381
    // confirmed-hit counter must not decrease either (checked subtraction).
    let post_hits = sefer_alloc::AllocCore::dbg_p381_large_cache_hits();
    let hits_delta = match post_hits.checked_sub(pre.large_cache_hits) {
        Some(v) => v,
        None => super::thp_die(&format!(
            "P429 diagnostic: independent P381 large-cache hit counter decreased during the timed region ({} -> {post_hits})",
            pre.large_cache_hits
        )),
    };
    // Impossible report state: the sparse control has no payload-touch
    // phase, and every touched page writes exactly one byte.
    if scenario == "large"
        && (phases.write_ns != 0 || phases.write_count != 0 || phases.write_bytes != 0)
    {
        super::thp_die("P429 diagnostic: large reported a nonzero payload-write phase");
    }
    if phases.write_bytes != phases.write_count {
        super::thp_die("P429 diagnostic: touch_pages bytes differ from the touched-page count");
    }
    // The two scenarios free every allocation before returning.
    if phases.alloc_count == 0
        || phases.free_count != phases.alloc_count
        || phases.alloc_bytes != phases.free_bytes
    {
        super::thp_die("P429 diagnostic: incomplete alloc/free phase accounting");
    }
    let activation = match requested(arm) {
        None => "{\"applicable\":false,\"requested\":null,\"publication\":null,\"resolved\":null,\"independent_p381_large_cache_hits_delta\":null,\"config_conflicts_delta\":null,\"counters\":null,\"supported_kernel\":null}".to_string(),
        Some(requested) => {
            let publication = match sefer_alloc::SeferAlloc::dbg_large_dense_publication() {
                (Some(a), Some(b)) => (a, b),
                other => super::thp_die(&format!(
                    "P429 diagnostic: dense publication unset after workload on arm {}: {other:?}",
                    arm_name(arm)
                )),
            };
            let resolved = sefer_alloc::SeferAlloc::dbg_large_dense_readback();
            if publication != resolved {
                super::thp_die(&format!(
                    "P429 diagnostic: dense publication {publication:?} != resolved {resolved:?} on arm {}",
                    arm_name(arm)
                ));
            }
            if requested != resolved {
                super::thp_die(&format!(
                    "P429 diagnostic: dense requested {requested:?} != resolved {resolved:?} on arm {}",
                    arm_name(arm)
                ));
            }
            if delta[5] != 0 {
                super::thp_die(&format!(
                    "P429 diagnostic: dense config conflict delta {} on a single-arm process (arm {})",
                    delta[5],
                    arm_name(arm)
                ));
            }
            // Handle B ON (`sefer_prefer_prefix`): every completed
            // Large-cache hit bumps the independent P381 counter AND the
            // P481 `prefix_hits` counter exactly once (adjacent bump sites
            // in `alloc_core_large.rs`), so the two deltas must agree.
            if requested.1 && hits_delta != delta[3] {
                super::thp_die(&format!(
                    "P429 diagnostic: independent P381 large-cache hit delta {hits_delta} != P481 prefix_hits delta {} on arm {}",
                    delta[3],
                    arm_name(arm)
                ));
            }
            let supported_kernel = match pre.kernel {
                Some(k) => k,
                None => super::thp_die("P429 diagnostic: missing kernel-support fact on a Sefer arm"),
            };
            activation_json(
                requested,
                publication,
                resolved,
                delta,
                hits_delta,
                supported_kernel,
            )
        }
    };
    Report {
        suffix: format!(
            ",\"p429_activation\":{activation},\"p429_windows\":{}",
            phases.json()
        ),
    }
}

#[cfg(not(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
)))]
pub(super) fn finish(scenario: &str, arm: Arm, pre: Option<Pre>, phases: Option<Phases>) -> Report {
    let _ = (scenario, arm, pre, phases);
    Report {
        suffix: String::new(),
    }
}

/// Per-counter `post - pre`, fail-closed on any decrease.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn checked_delta(post: [u64; 6], pre: [u64; 6]) -> [u64; 6] {
    let mut d = [0u64; 6];
    for i in 0..6 {
        d[i] = match post[i].checked_sub(pre[i]) {
            Some(v) => v,
            None => super::thp_die(&format!(
                "P429 diagnostic: P481 counter {i} decreased during the timed region"
            )),
        };
    }
    d
}

/// The arm's requested dense-handle pair, grounded in the config constants
/// its static actually passes to the allocator (see `arm::dense_request`).
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn requested(arm: Arm) -> Option<(bool, bool)> {
    arm.dense_request()
}

#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn activation_json(
    requested: (bool, bool),
    publication: (bool, bool),
    resolved: (bool, bool),
    delta: [u64; 6],
    hits_delta: u64,
    supported_kernel: bool,
) -> String {
    format!(
        "{{\"applicable\":true,\"requested\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"publication\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"resolved\":{{\"prefault_fresh_large\":{},\"prefer_used_large_prefix\":{}}},\"independent_p381_large_cache_hits_delta\":{},\"config_conflicts_delta\":{},\"counters\":{{\"prefault_eligible_calls\":{},\"prefault_kernel_accepted\":{},\"prefault_refusals\":{},\"prefix_hits\":{},\"prefix_deviations\":{}}},\"supported_kernel\":{}}}",
        requested.0,
        requested.1,
        publication.0,
        publication.1,
        resolved.0,
        resolved.1,
        hits_delta,
        delta[5],
        delta[0],
        delta[1],
        delta[2],
        delta[3],
        delta[4],
        supported_kernel
    )
}

/// `MADV_POPULATE_WRITE` is supported on native Linux with kernel
/// release 5.14 or newer. Android is explicitly not claimed by the product
/// handle and is therefore reported unsupported.
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn kernel_support() -> Result<bool, String> {
    let release = std::fs::read_to_string("/proc/sys/kernel/osrelease")
        .map_err(|e| format!("P429 diagnostic: cannot read /proc/sys/kernel/osrelease: {e}"))?;
    let release = release.trim();
    let (major, minor) = parse_kernel_release(release).ok_or_else(|| {
        format!("P429 diagnostic: unparseable kernel release {release:?} (expected major.minor)")
    })?;
    Ok((major, minor) >= (5, 14))
}

#[cfg(all(
    target_os = "android",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn kernel_support() -> Result<bool, String> {
    Ok(false)
}

#[cfg(all(
    not(any(target_os = "linux", target_os = "android")),
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn kernel_support() -> Result<bool, String> {
    Ok(false)
}

/// Parse the leading `major.minor` of a Linux release string (the rest may
/// be `-distro`, a build id, etc.).
#[cfg(all(
    target_os = "linux",
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn parse_kernel_release(release: &str) -> Option<(u64, u64)> {
    let mut parts = release
        .split(|c: char| !c.is_ascii_digit())
        .filter(|p| !p.is_empty());
    let major = parts.next()?.parse().ok()?;
    let minor = parts.next()?.parse().ok()?;
    Some((major, minor))
}

/// Stable arm labels for the failure messages.
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit",
    feature = "large-dense-levers"
))]
fn arm_name(arm: Arm) -> &'static str {
    match arm {
        Arm::Sefer => "sefer",
        Arm::SeferPool => "sefer_pool",
        Arm::SeferThp2 => "sefer_thp2",
        Arm::SeferThp4 => "sefer_thp4",
        Arm::SeferRm1 => "sefer_rm1",
        Arm::SeferRm4 => "sefer_rm4",
        Arm::SeferRmmin1 => "sefer_rmmin1",
        Arm::SeferNoadv => "sefer_noadv",
        Arm::SeferOff => "sefer_off",
        Arm::SeferAuto2 => "sefer_auto2",
        Arm::SeferAuto4 => "sefer_auto4",
        Arm::SeferUsable8 => "sefer_usable8",
        Arm::SeferCache512m => "sefer_cache512m",
        Arm::SeferCache1g => "sefer_cache1g",
        Arm::SeferCache2g => "sefer_cache2g",
        Arm::SeferCarve1 => "sefer_carve1",
        Arm::SeferCarve0 => "sefer_carve0",
        Arm::SeferCache1gIdle1 => "sefer_cache1g_idle1",
        Arm::SeferCache2gIdle1 => "sefer_cache2g_idle1",
        Arm::SeferIdle1 => "sefer_idle1",
        Arm::SeferStackA => "sefer_stack_a",
        Arm::SeferStackB => "sefer_stack_b",
        Arm::SeferStackC => "sefer_stack_c",
        Arm::SeferThp2Cache2g => "sefer_thp2_cache2g",
        Arm::SeferThp2Cache2gPrefix => "sefer_thp2_cache2g_prefix",
        Arm::SeferP606U2 => "p606_u2",
        Arm::SeferP606U1M => "p606_u1m",
        Arm::SeferP606U256K => "p606_u256k",
        Arm::SeferP606P256K => "p606_p256k",
        Arm::SeferP607B1G => "p607_b1g",
        Arm::SeferP607B512M => "p607_b512m",
        Arm::SeferP607B256M => "p607_b256m",
        Arm::SeferP607H512M => "p607_h512m",
        Arm::SeferP607ThpCap => "p607_thp_cap",
        Arm::SeferP607B1GCap => "p607_b1g_cap",
        Arm::SeferPrefault => "sefer_prefault",
        Arm::SeferPreferPrefix => "sefer_prefer_prefix",
        Arm::SeferLeanPool => "sefer_lean_pool",
        Arm::SeferLeanLarge => "sefer_lean_large",
        Arm::SeferCacheOff => "sefer_cache_off",
        Arm::SeferPoolOff => "sefer_pool_off",
        Arm::SeferFloor => "sefer_floor",
        Arm::SeferDecommitOn => "sefer_decommit_on",
        Arm::SeferP615A => "p615_a",
        Arm::SeferP615B => "p615_b",
        Arm::SeferP615Ab => "p615_ab",
        Arm::Mi => "mi",
        Arm::Sys => "sys",
        Arm::SeferDefault => "sefer_default",
        Arm::SeferFastAdv => "sefer_fast_adv",
        Arm::Region(_) => "region",
        #[cfg(feature = "large-region")]
        Arm::SeferRegionAlways => "sefer_region_always",
        #[cfg(judge_extra_arms)]
        Arm::Extra1 | Arm::Extra2 | Arm::Extra3 | Arm::Extra4 => "extra",
    }
}
