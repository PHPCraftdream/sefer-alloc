//! P404 tail diagnostic for the `large_dense` scenario (task #363).
//!
//! Activated ONLY when BOTH hold: the scenario is `large_dense` and the env
//! var `G1_TAIL_DIAG` equals exactly `1` (arbitrary non-`1` presence does
//! NOT activate). The diagnostic adds NO new sampling points: every
//! measurement sits at an existing [`super::scenarios::sample_smaps`] call
//! site of `large_dense` — the post-fill sample, the every-1000-replacements
//! samples, the `free_all` live-peak sample (taken BEFORE any free) and the
//! post-timer final sample — plus ONE process-start baseline read
//! (`/proc/self/stat` minflt and the D6 host THP files) taken before the
//! timed region as the D3 delta base.
//!
//! Boundary tagging (explicit, deterministic; existing points only): the
//! scenario calls the `tag_next_*` setters BEFORE its existing sampler
//! calls, and the untagged [`on_boundary`] hook (invoked by
//! `scenarios::sample_smaps`, a no-op unless a tag is pending) consumes one
//! tag per boundary. Tags:
//! - `initial_wave` — after the initial fill loop (before the k=0
//!   replacement sample, so the k=0 sampler call consumes NO tag and NO
//!   diagnostic read happens there; the P316 sample still runs).
//! - `replacement_{k}` — after exactly `k` replacements, only at the
//!   existing `k % 1000 == 0` cadence and only for `k > 0` (deterministic:
//!   the loop runs `k in 0..(5000 * scale)` and samples at k=0 plus every
//!   positive multiple of 1000 STRICTLY BELOW `(5000 * scale)`, so at scale
//!   1 the marks are 1000, 2000, 3000, 4000 — there is NO k=5000 sampler —
//!   and at scale 2 they end at 9000).
//! - `live_peak` — the `free_all` sampler call: after ALL replacements and
//!   BEFORE the first free (the live-set maximum).
//! - `final_frees` — the post-timer sampler call, taken immediately after
//!   the timer stops and BEFORE any other post-run diagnostic read, so its
//!   delta spans the teardown frees AND the post-timer wall_ns/timer-stop
//!   bookkeeping plus the immediately placed existing P316 sample (including
//!   that sample's probe work); the stat read's own self-effects at the D3
//!   endpoint are not separately attributable. Diagnostic-OFF runs are
//!   unaffected: `begin` returns false with no state/lock, and the EXISTING
//!   post-timer sample stays at its exact original late location
//!   (zero-change baseline).
//!   It is armed automatically once `live_peak` is recorded, so no extra
//!   call site is needed.
//!
//! D3 interval semantics: each `minflt_delta` is the checked difference of
//! the cumulative minor-fault counter between CONSECUTIVE boundary marks;
//! `final_frees` spans the teardown frees AND the immediate post-timer P316
//! sampler work at that boundary; the sampler read is part of that
//! boundary's possible minflt contribution, while the stat read's own
//! self-effects are not separable. The `live_peak` delta
//! covers the FINAL replacement chunk (up to the last 1000 replacements —
//! at scale 1 the last mark is 4000, so the chunk is roughly 1000
//! replacements) plus this boundary's probe overhead; it is NOT empty.
//!
//! D1/D5 scope (cost control): the expensive reads — the full
//! `/proc/self/smaps` census (D1) and the `/proc/self/smaps_rollup` read
//! (D5) — run ONLY at the `live_peak` boundary (the existing `free_all`
//! sampler call, the peak live set). The cheap single-line
//! `/proc/self/stat` read (D3) runs at the baseline and at every tagged
//! boundary. No smaps/rollup syscalls are added at any replacement mark;
//! no new sampler points exist.
//!
//! Boundary probe order and contamination (stated precisely): the existing
//! `sample_smaps` (P316) always runs FIRST at every boundary, and its own
//! rollup read may contribute to the FOLLOWING D3 interval. At `live_peak`
//! the census (`/proc/self/smaps`) and rollup (`/proc/self/smaps_rollup`)
//! also run before the stat read, so their work may contribute to the
//! live-peak delta. `/proc/self/stat` is the LAST measurement read, but its
//! own userspace read-buffer allocation/handling is not separately
//! attributable and may or may not appear in the returned count. No
//! zero-distortion claim is made, and the D3 boundary probe work is NOT
//! claimed to be fully included or uniform across arms: the equal probe
//! schedule on every arm at every boundary is a protocol feature of this
//! diagnostic, not proof of equal faults or equal cost.
//!
//! Measurements (all readers `cfg(target_os = "linux")`):
//! - D3 `tail_phase_minflt`: labelled per-boundary minor-fault deltas from
//!   `/proc/self/stat` field 10 (parsed after the LAST `)` so the
//!   parentheses of `comm` cannot shift the field). A DECREASING counter is
//!   a parse/regression error and fails closed.
//! - D1 `tail_census`: ONE snapshot at the `live_peak` boundary: anonymous
//!   allocator VMAs of `/proc/self/smaps` binned by VMA size (`<2`, `2-4`,
//!   `4-8`, `8-16`, `>=16` MiB); each bin reports the mapping count, summed
//!   `Rss`, summed `AnonHugePages`, and the counts of VMAs whose `VmFlags`
//!   include `hg` and `nh`. Anonymity criterion: the VMA header pathname (the
//!   ENTIRE remainder of the header line after the inode field, spaces
//!   preserved — the kernel does not quote it) is absent, or starts exactly
//!   `[anon:` or `[anon_shmem:`. Named specials (`[heap]`, `[stack]`,
//!   `[vdso]`, `[vvar]`, `[vsyscall]`, `[stack:...]` — any other bracketed
//!   name too) are counted in `named_special`; ordinary pathname mappings are
//!   counted in `file_backed` (both with mapping counts and summed `Rss`, so
//!   the census plus the excluded totals can be compared with the D5 rollup
//!   RSS via `rss_gap_pct`). Parsing is a PURE function
//!   (`parse_smaps(&str)`); the Linux reader only reads the file and calls
//!   it. P400 §5 specifies D1 at EVERY existing sample point; P404 scopes
//!   D1/D5 to the single `live_peak` point — an intentional cost-scope
//!   difference (no extra timed smaps reads), documented in the design.
//! - D5 `tail_rollup`: ONE snapshot at the same `live_peak` boundary:
//!   `Rss`/`AnonHugePages` from `/proc/self/smaps_rollup`, plus
//!   `rss_gap_pct` = `abs(census_total_rss - rollup_rss) * 100 /
//!   rollup_rss` (0.0 when both are zero; 100.0 when the rollup is zero but
//!   the census is not) and the boolean `rss_gap_over_5pct`. A gap above 5%
//!   is REPORTED, not a failure.
//! - D6 `tail_host_thp`: host THP state at the baseline (begin) and after
//!   the run (end): `/sys/kernel/mm/transparent_hugepage/{enabled,defrag}`
//!   and `/sys/kernel/mm/transparent_hugepage/khugepaged/{pages_collapsed,
//!   full_scans,pages_to_scan,collapse_failed}`. `collapse_failed` is a
//!   P400-D6 alignment extension (P400 names it; the P404 user spec names
//!   `pages_to_scan`; BOTH are reported, both nullable). D6 is OPTIONAL: an
//!   unavailable entry is JSON `null` and NEVER fails the run.
//!
//! Failure policy (fail closed): D3/D1/D5 are MANDATORY on Linux while the
//! diagnostic is active — any read or parse error (including a decreasing
//! minflt) prints a diagnostic and exits with code 2 BEFORE any JSON is
//! produced. Off Linux the four `tail_*` fields are JSON `null` (no reads,
//! no failure).
//!
//! Allocation policy: the record container is preallocated once in
//! `begin` (capacity 16 — the maximum boundary count at the judge's
//! `scale <= 2` is 1 fill + 10 replacement marks + live peak + final frees
//! = 13), so no container growth happens in the measured window. The
//! mandatory `/proc` read buffers (`std::fs::read_to_string`) DO allocate
//! per read; that cost and its possible minflt contribution are declared,
//! not denied. JSON formatting happens after the timer stops.
//!
//! JSON shape (appended keys only; every pre-existing field is preserved):
//! `,"tail_phase_minflt":[..],"tail_census":{..},"tail_rollup":{..},
//!  "tail_host_thp":{..}` — the D3 phases are labelled per boundary;
//! `tail_census` is a single labelled object at the live-set peak
//! (`{"label":"live_peak","bins":{..},"named_special":{..},
//! "file_backed":{..}}`), and `tail_rollup` is the matching
//! single labelled object (`{"label":"live_peak","rss_kib":N,
//! "anon_huge_kib":N,"rss_gap_pct":F,"rss_gap_over_5pct":B}`). The D1
//! comparison point is the peak live set (`live_peak`), never the post-free
//! state.

// Off Linux every reader and the Linux JSON body are compiled out, so the
// record/state structures are constructed but never read; Linux builds use
// every field. Silence the resulting dead-code/unused warnings module-wide.
#![allow(dead_code, unused_variables)]

use std::sync::Mutex;
use std::sync::OnceLock;

/// Bin labels of the D1 census, ascending by VMA size (bytes edges:
/// 2/4/8/16 MiB).
const BIN_LABELS: [&str; 5] = ["lt_2mib", "2_4mib", "4_8mib", "8_16mib", "ge_16mib"];
const BIN_EDGES: [u64; 5] = [0, 2 << 20, 4 << 20, 8 << 20, 16 << 20];

/// Preallocated record capacity: maximum boundaries at `scale <= 2`
/// (1 fill + 9 replacement marks (scale 2: 1000..9000) + live peak + final
/// frees = 12).
const RECORD_CAP: usize = 16;

/// One D1 census bin.
struct Bin {
    mappings: u64,
    rss_kib: u64,
    anon_huge_kib: u64,
    hg: u64,
    nh: u64,
}

impl Bin {
    const fn new() -> Self {
        Self {
            mappings: 0,
            rss_kib: 0,
            anon_huge_kib: 0,
            hg: 0,
            nh: 0,
        }
    }
}

/// One EXCLUDED mapping category (named specials / file-backed): mapping
/// count and summed `Rss` only (fail-closed on a missing `Rss` line;
/// `AnonHugePages`/`VmFlags` are not required for these categories).
struct Excluded {
    mappings: u64,
    rss_kib: u64,
}

impl Excluded {
    const fn new() -> Self {
        Self {
            mappings: 0,
            rss_kib: 0,
        }
    }
}

/// One D1 census snapshot: the anonymous-allocator bins plus the two
/// excluded categories, so the total census RSS is comparable with the D5
/// rollup RSS (`rss_gap_pct`).
struct Census {
    bins: [Bin; 5],
    named_special: Excluded,
    file_backed: Excluded,
}

impl Census {
    fn total_rss_kib(&self) -> u64 {
        self.bins.iter().map(|b| b.rss_kib).sum::<u64>()
            + self.named_special.rss_kib
            + self.file_backed.rss_kib
    }
}

/// Classification of a VMA header pathname (the ENTIRE remainder of the
/// header line after the inode field; the kernel does not quote it, so an
/// internal space is part of the name — classification is PREFIX-based
/// only). ANONYMOUS (`true`) when the pathname is absent, or starts exactly
/// `[anon:` or `[anon_shmem:` (this includes e.g. `[anon:name with space]`).
/// Any other bracketed name (`[heap]`, `[stack]`, `[vdso]`, `[vvar]`,
/// `[vsyscall]`, `[stack:...]` and unknown bracketed specials) is a named
/// special; every other pathname is file-backed.
fn is_anon_pathname(pathname: Option<&str>) -> bool {
    match pathname {
        None => true,
        Some(p) => p.starts_with("[anon:") || p.starts_with("[anon_shmem:"),
    }
}

/// Parse one smaps VMA header line WITHOUT splitting on the pathname's
/// internal spaces: the first five header fields (range/perms/offset/dev/
/// inode) are whitespace-separated, and the ENTIRE remainder after the inode
/// is the pathname (boundary-trimmed only). Returns `Some((start, end,
/// pathname))` when the line is a VMA header; `pathname` is `None` when the
/// remainder is empty.
fn parse_vma_header(line: &str) -> Option<(u64, u64, Option<&str>)> {
    // splitn(6) keeps the 6th part byte-exact (including internal spaces);
    // fewer than 6 parts means the line is a key-value line, not a header.
    let mut parts = line.splitn(6, char::is_whitespace);
    let range = parts.next()?;
    let perms = parts.next()?;
    let offset = parts.next()?;
    let dev = parts.next()?;
    let inode = parts.next()?;
    // CRITICAL: a no-pathname anonymous VMA header ends right after the
    // inode, so splitn(6) yields exactly FIVE parts (splitn never emits a
    // trailing empty part); default the pathname to "" in that case — the
    // empty string classifies as anonymous. For a header WITH a pathname,
    // the 6th part is the ENTIRE remainder, byte-exact (internal spaces
    // preserved); only leading separator whitespace is trimmed.
    let rest = parts.next().unwrap_or("");
    // Header plausibility: perms is the classic 4-char rwxp/s form, the
    // file offset is hex, the inode is decimal, and the range is two hex
    // numbers. Anything else is a key-value line.
    if perms.len() != 4 || u64::from_str_radix(offset, 16).is_err() || inode.parse::<u64>().is_err()
    {
        return None;
    }
    if !dev.contains(':') {
        return None;
    }
    let (s, e) = range.split_once('-')?;
    let s = u64::from_str_radix(s, 16).ok()?;
    let e = u64::from_str_radix(e, 16).ok()?;
    let pathname = rest.trim_start();
    Some((
        s,
        e,
        if pathname.is_empty() {
            None
        } else {
            Some(pathname)
        },
    ))
}

/// Bin index of a VMA size (bytes edges: 2/4/8/16 MiB).
fn size_bin(size: u64) -> usize {
    let mut b = 4;
    for (i, edge) in BIN_EDGES.iter().enumerate().rev() {
        if size >= *edge {
            b = i;
            break;
        }
    }
    b
}

/// PURE D1 parser (no I/O, no cfg gate): parse the full text of
/// `/proc/self/smaps` into a [`Census`]. Anonymous-allocator VMAs are binned
/// by size; named specials and file-backed VMAs are counted in their
/// excluded categories. Fail-closed: an anonymous VMA block without ALL of
/// `Rss`/`AnonHugePages`/`VmFlags` is an error; an excluded block without
/// `Rss` is an error. No per-line heap allocation for the binning itself.
fn parse_smaps(text: &str) -> Result<Census, String> {
    let mut bins = [Bin::new(), Bin::new(), Bin::new(), Bin::new(), Bin::new()];
    let mut named_special = Excluded::new();
    let mut file_backed = Excluded::new();
    // Current VMA under accumulation. excluded_category: 0 = named
    // special, 1 = file-backed.
    type Acc = (bool, u8, usize, u64, u64, bool, bool, bool);
    let mut cur: Option<Acc> = None;
    macro_rules! finish_cur {
        () => {
            if let Some((anon, ex, b, rss, ah, has_rss, has_ah, has_vf)) = cur.take() {
                if anon {
                    if !(has_rss && has_ah && has_vf) {
                        return Err(
                            "smaps: anonymous VMA missing mandatory Rss/AnonHugePages/VmFlags"
                                .to_string(),
                        );
                    }
                    bins[b].mappings += 1;
                    bins[b].rss_kib += rss;
                    bins[b].anon_huge_kib += ah;
                } else {
                    if !has_rss {
                        return Err("smaps: excluded VMA missing mandatory Rss".to_string());
                    }
                    let slot = if ex == 0 {
                        &mut named_special
                    } else {
                        &mut file_backed
                    };
                    slot.mappings += 1;
                    slot.rss_kib += rss;
                }
            }
        };
    }
    for line in text.lines() {
        if let Some((s, e, pathname)) = parse_vma_header(line) {
            finish_cur!();
            let anon = is_anon_pathname(pathname);
            // Excluded category of a non-anonymous VMA: any bracketed name
            // (named special) is 0; a plain path is file-backed (1).
            let ex = if anon || pathname.is_some_and(|p| p.starts_with('[')) {
                0
            } else {
                1
            };
            let b = size_bin(e.saturating_sub(s));
            cur = Some((anon, ex, b, 0, 0, false, false, false));
            continue;
        }
        let Some(v) = cur.as_mut() else { continue };
        let mut it = line.split_whitespace();
        let first = it.next().unwrap_or("");
        let mut val = || {
            it.next()
                .and_then(|t| t.parse::<u64>().ok())
                .ok_or_else(|| format!("smaps: bad {first} line"))
        };
        match first {
            "Rss:" => {
                v.3 = val()?;
                v.5 = true;
            }
            "AnonHugePages:" => {
                v.4 = val()?;
                v.6 = true;
            }
            "VmFlags:" => {
                let (anon, ..) = *v;
                if anon {
                    let b = v.2;
                    for f in it {
                        if f == "hg" {
                            bins[b].hg += 1;
                        } else if f == "nh" {
                            bins[b].nh += 1;
                        }
                    }
                }
                v.7 = true;
            }
            _ => {}
        }
    }
    finish_cur!();
    Ok(Census {
        bins,
        named_special,
        file_backed,
    })
}

/// Boundary tag (explicit, set before the existing sampler call).
#[derive(Clone, Copy)]
enum Tag {
    /// After the initial fill loop.
    InitialWave,
    /// After exactly `k` replacements (`k` a positive multiple of 1000).
    Rep(u64),
    /// `free_all`'s sampler call: after all replacements, before any free.
    LivePeak,
    /// The post-timer sampler call, after the teardown frees.
    FinalFrees,
}

impl Tag {
    fn label(self) -> String {
        match self {
            Tag::InitialWave => "initial_wave".to_string(),
            Tag::Rep(k) => format!("replacement_{k}"),
            Tag::LivePeak => "live_peak".to_string(),
            Tag::FinalFrees => "final_frees".to_string(),
        }
    }
}

/// One boundary record: cumulative minor faults (every tagged boundary) and
/// — only at the live-set peak — the D1 census and the D5 rollup.
struct Record {
    tag: Tag,
    minflt: u64,
    census: Option<Census>,
    rollup: Option<(u64, u64)>,
}

/// D6 host THP state (`None` = entry unavailable on this host; never an
/// error).
struct HostThp {
    enabled: Option<String>,
    defrag: Option<String>,
    pages_collapsed: Option<u64>,
    full_scans: Option<u64>,
    pages_to_scan: Option<u64>,
    /// P400-D6 alignment extension: both `collapse_failed` (P400 wording)
    /// and `pages_to_scan` (P404 user spec) are reported, both nullable.
    collapse_failed: Option<u64>,
}

impl HostThp {
    const fn empty() -> Self {
        Self {
            enabled: None,
            defrag: None,
            pages_collapsed: None,
            full_scans: None,
            pages_to_scan: None,
            collapse_failed: None,
        }
    }
}

struct State {
    baseline_minflt: u64,
    /// Tag armed for the NEXT existing sampler call; `None` = consume
    /// nothing (e.g. the k=0 replacement sample).
    next_tag: Option<Tag>,
    records: Vec<Record>,
    host_begin: HostThp,
}

static STATE: OnceLock<Mutex<Option<State>>> = OnceLock::new();

/// True when the diagnostic is active for this run: scenario `large_dense`
/// and `G1_TAIL_DIAG` exactly `1`.
fn enabled(scenario: &str) -> bool {
    scenario == "large_dense" && std::env::var_os("G1_TAIL_DIAG").is_some_and(|v| v == "1")
}

fn die(msg: &str) -> ! {
    eprintln!("g1_wild_judge: tail_diag error: {msg}");
    std::process::exit(2);
}

// ── Linux readers (cfg(target_os = "linux") only) ──────────────────────────

/// Minor faults (field 10) of `/proc/self/stat`. The `comm` field may contain
/// spaces and parentheses, so parsing starts after the LAST `)`.
#[cfg(target_os = "linux")]
fn minflt_now() -> Result<u64, String> {
    let text =
        std::fs::read_to_string("/proc/self/stat").map_err(|e| format!("/proc/self/stat: {e}"))?;
    let close = text
        .rfind(')')
        .ok_or("/proc/self/stat: no ')' (bad format)")?;
    let mut it = text[close + 1..].split_whitespace();
    // After ')': fields 3.. — state(3) ppid(4) pgrp(5) session(6) tty_nr(7)
    // tpgid(8) flags(9), then minflt(10) = the 8th token after ')'.
    for _ in 0..7 {
        it.next().ok_or("/proc/self/stat: truncated fields")?;
    }
    it.next()
        .ok_or("/proc/self/stat: missing minflt")?
        .parse::<u64>()
        .map_err(|e| format!("/proc/self/stat minflt parse: {e}"))
}

/// D1 census: read `/proc/self/smaps` and run the PURE [`parse_smaps`].
#[cfg(target_os = "linux")]
fn census_now() -> Result<Census, String> {
    let text = std::fs::read_to_string("/proc/self/smaps")
        .map_err(|e| format!("/proc/self/smaps: {e}"))?;
    parse_smaps(&text)
}

/// D5 rollup: `(Rss_kib, AnonHugePages_kib)` from `/proc/self/smaps_rollup`.
#[cfg(target_os = "linux")]
fn rollup_now() -> Result<(u64, u64), String> {
    let text = std::fs::read_to_string("/proc/self/smaps_rollup")
        .map_err(|e| format!("/proc/self/smaps_rollup: {e}"))?;
    let mut rss = None;
    let mut ah = None;
    for line in text.lines() {
        let mut it = line.split_whitespace();
        match it.next().unwrap_or("") {
            "Rss:" => {
                rss = Some(
                    it.next()
                        .and_then(|t| t.parse::<u64>().ok())
                        .ok_or("rollup: bad Rss")?,
                );
            }
            "AnonHugePages:" => {
                ah = Some(
                    it.next()
                        .and_then(|t| t.parse::<u64>().ok())
                        .ok_or("rollup: bad AnonHugePages")?,
                );
            }
            _ => {}
        }
    }
    match (rss, ah) {
        (Some(r), Some(a)) => Ok((r, a)),
        _ => Err("rollup: missing Rss/AnonHugePages".to_string()),
    }
}

/// D6 host THP read; every entry is optional and NEVER fails. The mode
/// entries (`enabled`, `defrag`) report the BRACKET-SELECTED mode (the
/// kernel prints e.g. `always [madvise] never`; the value here is
/// `madvise`), with a safe fallback to the full trimmed line when the
/// content carries no brackets; unavailable files stay `null`.
#[cfg(target_os = "linux")]
fn host_thp_now() -> HostThp {
    let mode = |p: &str| {
        std::fs::read_to_string(p).ok().map(|t| {
            let t = t.trim();
            match (t.find('['), t.find(']')) {
                (Some(a), Some(b)) if b > a => t[a + 1..b].to_string(),
                _ => t.to_string(),
            }
        })
    };
    let u = |p: &str| {
        std::fs::read_to_string(p)
            .ok()
            .and_then(|t| t.trim().parse::<u64>().ok())
    };
    HostThp {
        enabled: mode("/sys/kernel/mm/transparent_hugepage/enabled"),
        defrag: mode("/sys/kernel/mm/transparent_hugepage/defrag"),
        pages_collapsed: u("/sys/kernel/mm/transparent_hugepage/khugepaged/pages_collapsed"),
        full_scans: u("/sys/kernel/mm/transparent_hugepage/khugepaged/full_scans"),
        pages_to_scan: u("/sys/kernel/mm/transparent_hugepage/khugepaged/pages_to_scan"),
        collapse_failed: u("/sys/kernel/mm/transparent_hugepage/khugepaged/collapse_failed"),
    }
}

// ── Run hooks ──────────────────────────────────────────────────────────────

/// Process-start baseline: called once per run before the timed region.
/// Returns FALSE when the diagnostic is inactive (strict no-op — no state,
/// no lock) and TRUE after successful active initialization on either
/// platform; the caller captures this BEFORE the timer (the already-needed
/// env check) so no state access happens after the timer. The D3 baseline
/// minflt read is mandatory on Linux (fail closed); the D6 host THP read
/// never fails. This is the ONLY place that initializes the state (the
/// `OnceLock`/`Mutex` are touched nowhere else when the diagnostic is off).
pub(crate) fn begin(scenario: &str) -> bool {
    if !enabled(scenario) {
        return false;
    }
    // Publish the state FIRST (OnceLock/Mutex initialization and the State
    // value, including the preallocated record container and the D6 sysfs
    // reads), so every potentially-faulting setup precedes the baseline and
    // cannot leak into `initial_wave`; `minflt_now()` is then the FINAL
    // operation of `begin`, taken through the already-acquired guard with no
    // further syscalls, and the baseline is assigned to the live State
    // immediately before the timer. The stat read itself is unavoidable and
    // its own read-buffer handling may or may not add faults to the returned
    // count — the baseline may carry a small self-read effect; no zero-effect
    // claim is made.
    #[cfg(target_os = "linux")]
    {
        let mut g = match STATE.get_or_init(|| Mutex::new(None)).lock() {
            Ok(g) => g,
            Err(_) => die("state mutex poisoned at begin"),
        };
        let host_begin = host_thp_now();
        *g = Some(State {
            baseline_minflt: 0,
            next_tag: None,
            records: Vec::with_capacity(RECORD_CAP),
            host_begin,
        });
        let minflt = match minflt_now() {
            Ok(v) => v,
            Err(e) => die(&format!("baseline {e}")),
        };
        let Some(st) = g.as_mut() else {
            die("tail_diag state lost between publication and baseline")
        };
        st.baseline_minflt = minflt;
        true
    }
    #[cfg(not(target_os = "linux"))]
    {
        let mut g = match STATE.get_or_init(|| Mutex::new(None)).lock() {
            Ok(g) => g,
            Err(_) => die("state mutex poisoned at begin"),
        };
        *g = Some(State {
            baseline_minflt: 0,
            next_tag: None,
            records: Vec::with_capacity(RECORD_CAP),
            host_begin: HostThp::empty(),
        });
        true
    }
}

/// Arm a tag for the NEXT existing sampler call. No-op (no state, no
/// allocation) when the diagnostic is off.
fn arm(tag: Tag) {
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        // The diagnostic is active (state was initialized), so a poisoned
        // lock is a mandatory-path failure: fail closed, never silently
        // drop the tag.
        Err(_) => die("state mutex poisoned while arming a boundary tag"),
    };
    let Some(st) = g.as_mut() else {
        // STATE exists only after `begin` (diagnostic active); a missing
        // value must fail closed, never silently drop the tag.
        die("tail_diag state missing while arming a boundary tag")
    };
    st.next_tag = Some(tag);
}

/// Arm `initial_wave` for the next sampler call (the post-fill sample).
pub(crate) fn tag_next_initial_wave() {
    arm(Tag::InitialWave);
}

/// Arm `replacement_{k}` for the next sampler call; only called for
/// positive multiples of 1000 by the scenario.
pub(crate) fn tag_next_replacement(k: u64) {
    arm(Tag::Rep(k));
}

/// Arm `live_peak` for the next sampler call (the `free_all` call, taken
/// before any free).
pub(crate) fn tag_next_live_peak() {
    arm(Tag::LivePeak);
}

/// Consume one pending tag at an EXISTING sampler call site (invoked from
/// [`super::scenarios::sample_smaps`], which stays the only sampling
/// cadence). Without a pending tag — or when the diagnostic is off, in
/// which case the `OnceLock` is never initialized — this is a strict no-op
/// (no lock acquisition beyond `STATE.get()`, no read).
pub(crate) fn on_boundary() {
    let Some(slot) = STATE.get() else { return };
    let mut g = match slot.lock() {
        Ok(g) => g,
        // STATE exists only after `begin` (diagnostic active), so a poisoned
        // lock must fail closed, not skip the boundary.
        Err(_) => die("state mutex poisoned at a boundary"),
    };
    let Some(st) = g.as_mut() else {
        // Same: an initialized STATE with a missing value means the active
        // diagnostic lost its state; fail closed instead of skipping the
        // boundary. (The untagged k=0 sampler call is a Some(State) with
        // `next_tag == None` below and stays a no-op.)
        die("tail_diag state missing at a boundary")
    };
    let Some(tag) = st.next_tag.take() else {
        return;
    };
    #[cfg(target_os = "linux")]
    {
        // Probe scope (cost control): the heavy smaps/rollup reads run ONLY
        // at the live-set peak; every other boundary takes only the cheap
        // single-line stat read. Probe order at live_peak (declared,
        // deliberate): census, rollup, THEN minflt — their work may
        // contribute to the live-peak delta; stat is the last measurement
        // read but its own buffer handling is not separately attributable.
        let (census, rollup) = if matches!(tag, Tag::LivePeak) {
            let census = match census_now() {
                Ok(c) => c,
                Err(e) => die(&e),
            };
            let rollup = match rollup_now() {
                Ok(r) => r,
                Err(e) => die(&e),
            };
            (Some(census), Some(rollup))
        } else {
            (None, None)
        };
        let minflt = match minflt_now() {
            Ok(v) => v,
            Err(e) => die(&e),
        };
        st.records.push(Record {
            tag,
            minflt,
            census,
            rollup,
        });
        if matches!(tag, Tag::LivePeak) {
            // The next existing sampler call is the post-timer final sample;
            // arm it automatically (no extra call site).
            st.next_tag = Some(Tag::FinalFrees);
        }
    }
}

/// End of run, before the RESULT JSON: D6 end read, then the appended JSON.
/// Empty string when the diagnostic is off — and the `OnceLock` is not even
/// initialized, so this is a true no-op for every other consumer. On Linux,
/// mandatory reads have already failed closed at their boundaries; the D3
/// deltas are re-checked here (a decreasing counter fails closed) BEFORE
/// any JSON is produced.
pub(crate) fn finish_json() -> String {
    let Some(slot) = STATE.get() else {
        return String::new();
    };
    let mut g = match slot.lock() {
        Ok(g) => g,
        // The state exists (diagnostic was active), so the mandatory tail
        // fields would be silently omitted: fail closed instead of returning
        // an empty string.
        Err(_) => die("state mutex poisoned at finish"),
    };
    let Some(st) = g.take() else {
        // STATE exists only after `begin` (diagnostic active, on every
        // target); a missing value would silently omit the mandatory tail
        // keys — fail closed instead of returning an empty string.
        die("tail_diag state missing at finish")
    };
    #[cfg(target_os = "linux")]
    {
        let host_end = host_thp_now();
        let mut phases = String::from("[");
        if st.records.len() < 3 {
            die(&format!(
                "expected >= 3 tail_diag boundaries (initial wave, replacements/live peak, final frees), got {}",
                st.records.len()
            ));
        }
        // D3 completeness: the sequence must START at the initial wave and
        // END at the post-teardown final-frees sample; a truncated boundary
        // sequence fails closed before any JSON is produced.
        if !matches!(st.records.first().map(|r| &r.tag), Some(Tag::InitialWave)) {
            die("tail_diag boundary sequence does not start with initial_wave");
        }
        if !matches!(st.records.last().map(|r| &r.tag), Some(Tag::FinalFrees)) {
            die("tail_diag boundary sequence does not end with final_frees");
        }
        let mut prev = st.baseline_minflt;
        for (i, rec) in st.records.iter().enumerate() {
            // Fail closed on a decreasing counter (parse/regression error);
            // no silent saturation.
            let Some(delta) = rec.minflt.checked_sub(prev) else {
                die(&format!(
                    "minflt decreased at boundary {} ({} < {})",
                    rec.tag.label(),
                    rec.minflt,
                    prev
                ));
            };
            if i > 0 {
                phases.push(',');
            }
            phases.push_str(&format!(
                "{{\"label\":\"{}\",\"minflt_delta\":{}}}",
                rec.tag.label(),
                delta
            ));
            prev = rec.minflt;
        }
        phases.push(']');
        // D1/D5: exactly one snapshot, at the live-set peak. Mandatory: a
        // missing live-peak record is a regression and fails closed.
        let Some(peak) = st.records.iter().find(|r| matches!(r.tag, Tag::LivePeak)) else {
            die("no live_peak boundary was recorded");
        };
        let Some(census) = peak.census.as_ref() else {
            die("live_peak record has no census");
        };
        let Some(rollup) = peak.rollup else {
            die("live_peak record has no rollup");
        };
        let census_json = {
            let mut s = format!("{{\"label\":\"live_peak\",\"bins\":{{");
            for (b, name) in BIN_LABELS.iter().enumerate() {
                if b > 0 {
                    s.push(',');
                }
                let bin = &census.bins[b];
                s.push_str(&format!(
                    "\"{name}\":{{\"mappings\":{},\"rss_kib\":{},\"anon_huge_kib\":{},\"vmflags_hg\":{},\"vmflags_nh\":{}}}",
                    bin.mappings, bin.rss_kib, bin.anon_huge_kib, bin.hg, bin.nh
                ));
            }
            let excluded = |name: &str, e: &Excluded| {
                format!(
                    ",\"{name}\":{{\"mappings\":{},\"rss_kib\":{}}}",
                    e.mappings, e.rss_kib
                )
            };
            s.push_str("}");
            s.push_str(&excluded("named_special", &census.named_special));
            s.push_str(&excluded("file_backed", &census.file_backed));
            s.push('}');
            s
        };
        // rss_gap_pct: absolute percent gap between the census total RSS
        // (bins + excluded categories) and the D5 rollup RSS. Zero
        // denominator defined safely: 0.0 when both are zero, 100.0 when
        // the rollup is zero but the census is not. A gap above 5% sets the
        // boolean flag and is REPORTED, never a failure.
        let census_total_rss = census.total_rss_kib();
        let rss_gap_pct = if rollup.0 == 0 {
            if census_total_rss == 0 {
                0.0
            } else {
                100.0
            }
        } else {
            (census_total_rss as f64 - rollup.0 as f64).abs() * 100.0 / rollup.0 as f64
        };
        let rollup = format!(
            "{{\"label\":\"live_peak\",\"rss_kib\":{},\"anon_huge_kib\":{},\"rss_gap_pct\":{rss_gap_pct:.3},\"rss_gap_over_5pct\":{}}}",
            rollup.0,
            rollup.1,
            rss_gap_pct > 5.0
        );
        let host = |h: &HostThp| -> String {
            let s = |v: &Option<String>| match v {
                Some(x) => format!("\"{x}\""),
                None => "null".to_string(),
            };
            let u = |v: &Option<u64>| v.map_or_else(|| "null".to_string(), |x| x.to_string());
            format!(
                "{{\"enabled\":{},\"defrag\":{},\"khugepaged\":{{\"pages_collapsed\":{},\"full_scans\":{},\"pages_to_scan\":{},\"collapse_failed\":{}}}}}",
                s(&h.enabled),
                s(&h.defrag),
                u(&h.pages_collapsed),
                u(&h.full_scans),
                u(&h.pages_to_scan),
                u(&h.collapse_failed)
            )
        };
        format!(
            ",\"tail_phase_minflt\":{phases},\"tail_census\":{census_json},\"tail_rollup\":{rollup},\"tail_host_thp\":{{\"begin\":{},\"end\":{}}}",
            host(&st.host_begin),
            host(&host_end)
        )
    }
    #[cfg(not(target_os = "linux"))]
    {
        // Off Linux: no reads at all, every value null, never a failure.
        ",\"tail_phase_minflt\":null,\"tail_census\":null,\"tail_rollup\":null,\"tail_host_thp\":null".to_string()
    }
}
