//! Task #318 review — first-touch probe: fresh anonymous mappings, one
//! (cell) per process, timer wrapped ONLY around the timed volatile
//! writes.
//!
//! ## Why this exists
//!
//! The p313 fault probe pays getrusage around whole phases; here the
//! question is narrower: for a FIRST-touch write sweep of a fresh anon
//! mapping, how much wall time and how many minor/major faults does the
//! kernel charge the timed writes themselves — and did THP actually hand
//! out huge pages (AnonHugePages growth) for the huge-advised cells?
//!
//! ## Cells (first CLI argument; ONE cell per process)
//!
//! - `small143`       — 143 × 4096 B pages, fresh anon mapping advised
//!   `MADV_NOHUGEPAGE`, cold touch inside the timer: 143 writes, one per
//!   4 KiB page.
//! - `huge1`          — one fresh 2 MiB-aligned inner region of a
//!   (2 MiB + 2 MiB) mapping, advised `MADV_HUGEPAGE`. The timer does
//!   EXACTLY ONE volatile single-byte write, at a FIXED page-aligned
//!   offset in the region (we use the region start, offset 0). The
//!   over-map exists purely so the aligned window always fits; the
//!   ORIGINAL base+length is retained for `munmap`.
//! - `resident143`    — control for `small143`: identical mapping/advice,
//!   but the SAME mapped region is PRE-TOUCHED (identical per-page
//!   volatile-write sweep, 143 writes) BEFORE the timer, so the timed
//!   sweep should show ~zero faults.
//! - `resident_huge1` — control for `huge1`: identical mapping/advice;
//!   all 512 pages are PRE-TOUCHED before the timer to obtain the huge
//!   backing, then the timer does exactly one volatile write.
//!
//! ## THP mode contract (fail-fast, exit 2 BEFORE any measurement)
//!
//! One shared parsing contract (driver and reducer mirror it, defined in
//! `thp`): `thp_mode_raw` is the exact trimmed sysfs string from
//! `/sys/kernel/mm/transparent_hugepage/enabled`; `thp_mode` is the
//! bracketed `[...]` token extracted from it. If there is no bracketed
//! token, or the token is not one of `madvise` | `always` | `never`, or
//! the file is unreadable, the driver fails with exit 2 before any
//! mapping, pretouch, or timing.
//!
//! ## Hard boundaries
//!
//! Mapping, madvise, pretouch (controls), and the smaps/rusage baseline
//! snapshots are all taken BEFORE `Instant::now`; the post snapshots
//! immediately after the touch loop, so every delta spans exactly the
//! timed region. Ordering is deliberate: pre-timer the SMAPS snapshot is
//! taken BEFORE the rusage snapshot, so the smaps reader's own
//! allocations (String buffers) do not pollute the timed minor-fault
//! delta; post-timer getrusage is read FIRST, then smaps. munmap, JSON
//! formatting, and sysfs/proc reads outside those points are untimed. The
//! timed region is exactly the volatile write loop (no allocation, no
//! formatting, no sysfs or /proc reads inside). `ns_total` is taken with
//! `std::time::Instant` around the timed writes only.
//!
//! ## `ns_per_cycle` definition (documented contract)
//!
//! `ns_per_cycle = ns_total / touches` (integer division), where
//! `touches` is the number of volatile writes performed inside the timer
//! (143 for the small cells, 1 for the huge cells). One "cycle" is one
//! timed volatile write; reducer decisions MUST compare the full
//! `ns_total`, never `ns_per_cycle` (it loses remainder precision and,
//! for huge cells, is just `ns_total`).
//!
//! ## Huge-page activation contract (reducer-facing)
//!
//! Three smaps snapshots are taken, all strictly OUTSIDE the timer:
//!
//! 1. `activation_pre` — BEFORE the mapping is created (pre-mapping).
//! 2. `pre`            — after any control pretouch, immediately
//!    pre-timer.
//! 3. `post`           — immediately post-timer (after the post rusage
//!    read).
//!
//! The JSON carries `anon_huge_pages_kb_before` / `_after` (the timed
//! region: `pre` -> `post`, null when unavailable) and
//! `anon_huge_pages_kb_delta` (their difference).
//!
//! ACTIVATION SEMANTICS for `huge_activation_kb_delta`:
//! - `resident_huge1` (and `resident143`): pre-MAPPING baseline
//!   (`activation_pre`) -> PRE-TIMER (`pre`) difference, i.e. the huge
//!   activation performed by the pretouch itself, before timing.
//! - `huge1`: PRE-TIMER pre-touch snapshot (`pre`) -> POST-TIMER (`post`)
//!   difference, i.e. any activation attributable to the timed first
//!   touch.
//!
//! ACTIVATION ORACLE (runs BEFORE the timer, after the pretouch): for
//! `resident_huge1`, the pre-timer activation delta
//! (`pre.anon_huge_kb - activation_pre.anon_huge_kb`) must be at least
//! `HUGE_OBTAINED_KB` (2048 kB = one 2 MiB huge page). If it is not
//! (or smaps is unavailable), `huge_not_obtained = true` is set before
//! timing. After timing, `huge_not_obtained` is also true whenever the
//! cell's `huge_activation_kb_delta` is null or < 2048 kB. The timed
//! fault deltas of BOTH huge cells are validated post-timer: they must
//! lie in `0..=8` minor faults, else the run dies with exit 2 (a fresh
//! `huge1` first touch may cost a few faults; a verified-resident
//! control must cost essentially none).
//!
//! ## No allocator
//!
//! NO `#[global_allocator]` is installed; the probe touches raw mmap
//! memory via FFI, never the Sefer or mimalloc allocators. Rust std
//! runtime allocations (JSON formatting, smaps reads) happen strictly
//! outside the timed region.
//!
//! Off-Linux targets COMPILE (all native calls are cfg-gated) but the
//! binary dies explicitly (`unsupported on <target os>`, exit 2) if
//! invoked there — the guard runs before any mmap/madvise/munmap call.
//!
//! One JSON line on stdout per run, keys in this exact order:
//! `{cell,pages,touches,ns_per_cycle,ns_total,minflt_delta,majflt_delta,
//! rss_kb_before,rss_kb_after,anon_huge_pages_kb_before,
//! anon_huge_pages_kb_after,anon_huge_pages_kb_delta,
//! huge_activation_kb_delta,thp_mode_raw,thp_mode,pretouched,
//! huge_not_obtained}`.

#[path = "p318_first_touch_probe/cell.rs"]
mod cell;
#[path = "p318_first_touch_probe/ffi.rs"]
mod ffi;
#[path = "p318_first_touch_probe/mapped.rs"]
mod mapped;
#[path = "p318_first_touch_probe/rusage.rs"]
mod rusage;
#[path = "p318_first_touch_probe/smaps.rs"]
mod smaps;
#[path = "p318_first_touch_probe/thp.rs"]
mod thp;

use cell::Cell;
use mapped::Mapped;

/// AnonHugePages growth (kB) required to declare huge pages "obtained":
/// one 2 MiB huge page = 2048 kB.
const HUGE_OBTAINED_KB: u64 = 2048;

/// Post-timer validation bound for the timed minor-fault delta of BOTH
/// huge cells (fresh first touch or verified-resident single write).
const HUGE_MAX_TIMED_MINFLT: u64 = 8;

fn die(msg: &str) -> ! {
    eprintln!("p318_first_touch_probe: {msg}");
    std::process::exit(2);
}

fn main() {
    // Off-Linux guard FIRST: nothing below (no mmap/madvise/munmap) runs.
    if !cfg!(target_os = "linux") {
        die(&format!("unsupported on {}", std::env::consts::OS));
    }
    let arg = match std::env::args().nth(1) {
        Some(a) => a,
        None => die(
            "first CLI argument must be a cell: small143 | huge1 | resident143 | resident_huge1",
        ),
    };
    let cell = match Cell::parse(&arg) {
        Some(c) => c,
        None => die(&format!(
            "cell must be `small143`, `huge1`, `resident143` or `resident_huge1`, got `{arg}`"
        )),
    };

    // ---- FAIL-FAST: THP mode via the ONE shared parsing contract ------
    // The shared parser (thp::ThpMode::parse) accepts all three kernel
    // modes; this driver then REFUSES any non-madvise result with exit 2
    // BEFORE any measurement (mapping/pretouch/timing): the task requires
    // active mode madvise, and the reducer only carries madvise-only
    // hypotheses. `always` is not allowed as a decision host.
    let thp_mode = match thp::active() {
        Some(t) => t,
        None => die("THP mode unusable: no bracketed token in \
             /sys/kernel/mm/transparent_hugepage/enabled or token not one \
             of madvise|always|never"),
    };
    if thp_mode.mode != "madvise" {
        die(&format!(
            "THP active mode `{}` is not madvise: probe requires active \
             mode madvise (reducer carries only madvise hypotheses); \
             raw={}",
            thp_mode.mode, thp_mode.raw
        ));
    }

    // ---- outside timer: PRE-MAPPING smaps baseline --------------------
    // Taken BEFORE `Mapped::new` so the resident-cell activation delta
    // spans pre-mapping -> pre-timer exactly as contracted.
    let smaps_activation_pre = smaps::snapshot();

    // ---- outside timer: mapping + advice -----------------------------
    let mapped = Mapped::new(cell);

    // ---- outside timer: control pretouch of the SAME region ----------
    if cell.is_control() {
        mapped.pretouch();
    }

    // ---- outside timer: PRE-TIMER snapshots (ORDER MATTERS) ----------
    // SMAPS first: its reader allocates (String buffers); taking it
    // BEFORE the rusage baseline keeps those allocations' minor faults
    // OUT of the timed fault delta.
    let smaps_pre = smaps::snapshot();
    // ACTIVATION ORACLE (pre-timer, before timing): `resident_huge1`
    // must already be huge-backed by its pretouch — activation delta
    // pre-mapping -> pre-timer >= 2048 kB — otherwise the control is
    // flagged (huge_not_obtained) before any timing happens.
    // The NOHUGEPAGE cells never obtain huge pages by construction (driver and
    // reducer require true there); the huge cells start false and are judged below.
    let mut huge_not_obtained = !cell.is_huge();
    if cell == Cell::ResidentHuge1 {
        let pre_activation_delta = match (smaps_activation_pre.anon_huge_kb, smaps_pre.anon_huge_kb)
        {
            (Some(a), Some(b)) => Some(b.saturating_sub(a)),
            _ => None,
        };
        huge_not_obtained = match pre_activation_delta {
            Some(d) => d < HUGE_OBTAINED_KB,
            None => true,
        };
    }
    // rusage baseline LAST, immediately before the timer.
    let faults_pre = rusage::snapshot();

    // ---- THE TIMER ----------------------------------------------------
    // small cells: 143 volatile writes, one per 4 KiB page.
    // huge cells:  EXACTLY ONE volatile byte write at a FIXED page-aligned
    //              offset (region start) of the fresh 2 MiB region.
    let start = std::time::Instant::now();
    if cell.is_huge() {
        mapped.touch_once();
    } else {
        mapped.touch_pages();
    }
    let elapsed = start.elapsed();

    // ---- post snapshots: IMMEDIATELY after the timer (ORDER MATTERS) --
    // getrusage FIRST, then smaps (so post-rusage is not delayed by the
    // smaps reader's allocations/faults).
    let faults_post = rusage::snapshot();
    let smaps_post = smaps::snapshot();

    // ---- outside timer: teardown, then deltas ------------------------
    mapped.unmap();
    let (minflt_delta, majflt_delta) = faults_pre.delta(faults_post);

    // ---- post-timer validation: huge timed fault deltas in 0..=8 ------
    if cell.is_huge() && minflt_delta > HUGE_MAX_TIMED_MINFLT {
        die(&format!(
            "huge cell {} timed minflt_delta {minflt_delta} > \
             {HUGE_MAX_TIMED_MINFLT}: backing not resident as contracted",
            cell.name()
        ));
    }

    // ---- outside timer: huge deltas (reducer contract) ---------------
    // `huge_delta` spans exactly the timed region (preserved as-is).
    let huge_delta = match (smaps_pre.anon_huge_kb, smaps_post.anon_huge_kb) {
        (Some(a), Some(b)) => Some(b.saturating_sub(a)),
        _ => None,
    };
    // ACTIVATION SEMANTICS (see module docs):
    // - resident cells: pre-MAPPING -> PRE-TIMER difference (activation
    //   performed by the pretouch, outside timing).
    // - huge1: PRE-TIMER -> POST-TIMER difference (activation attributable
    //   to the timed first touch).
    let huge_activation_delta = if cell.is_control() {
        match (smaps_activation_pre.anon_huge_kb, smaps_pre.anon_huge_kb) {
            (Some(a), Some(b)) => Some(b.saturating_sub(a)),
            _ => None,
        }
    } else {
        match (smaps_pre.anon_huge_kb, smaps_post.anon_huge_kb) {
            (Some(a), Some(b)) => Some(b.saturating_sub(a)),
            _ => None,
        }
    };
    // Explicit flag: huge pages NOT obtained — judged on the ACTIVATION
    // delta (plus the pre-timer oracle for `resident_huge1`). True whenever
    // the delta is missing (smaps unavailable) or below one 2 MiB huge
    // page — an unusable large-page run is always explicitly marked, never
    // silent.
    if cell.is_huge() {
        let activation_ok = match huge_activation_delta {
            Some(d) => d >= HUGE_OBTAINED_KB,
            None => false,
        };
        huge_not_obtained = huge_not_obtained || !activation_ok;
    }

    let ns = elapsed.as_nanos();
    let touches = cell.touches() as u128;
    // DOCUMENTED: ns_per_cycle = ns_total / touches (integer division);
    // one cycle = one timed volatile write. Reducers compare ns_total.
    let ns_per_cycle = ns / touches.max(1);

    println!(
        concat!(
            r#"{{"cell":"{}","pages":{},"touches":{},"ns_per_cycle":{},"ns_total":{},"#,
            r#""minflt_delta":{},"majflt_delta":{},"#,
            r#""rss_kb_before":{},"rss_kb_after":{},"#,
            r#""anon_huge_pages_kb_before":{},"anon_huge_pages_kb_after":{},"#,
            r#""anon_huge_pages_kb_delta":{},"huge_activation_kb_delta":{},"#,
            r#""thp_mode_raw":"{}","thp_mode":"{}","pretouched":{},"#,
            r#""huge_not_obtained":{}}}"#
        ),
        cell.name(),
        cell.pages(),
        cell.touches(),
        ns_per_cycle,
        ns,
        minflt_delta,
        majflt_delta,
        opt_json(smaps_pre.rss_kb),
        opt_json(smaps_post.rss_kb),
        opt_json(smaps_pre.anon_huge_kb),
        opt_json(smaps_post.anon_huge_kb),
        opt_json(huge_delta),
        opt_json(huge_activation_delta),
        json_escape(&thp_mode.raw),
        json_escape(&thp_mode.mode),
        cell.is_control(),
        huge_not_obtained,
    );
}

/// JSON rendering of an optional u64: number or null.
fn opt_json(v: Option<u64>) -> String {
    match v {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    }
}

/// JSON string escaping: backslash, quote, and control characters are the
/// only bytes that can break a quoted JSON string; sysfs text is UTF-8
/// lossy-read, so non-ASCII passes through as raw UTF-8 (valid JSON).
fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '"' => out.push_str("\\\""),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out
}
