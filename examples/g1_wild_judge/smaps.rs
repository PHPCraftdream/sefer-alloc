//! P316 `/proc/self/smaps` snapshot (task #316): when the driver sets
//! `G1_SMAPS_SNAPSHOT=1`, every sampler call site parses `/proc/self/smaps`
//! and, if the current total `AnonHugePages` exceeds the best sample so far,
//! stores a compact one-line JSON summary. At the end of the run
//! [`write_out`] writes the stored best line to the file named by
//! `G1_SMAPS_OUT` (exact path chosen by the driver) and echoes it on stderr
//! as `SMAPS_JSON <json>` for child diagnostics.
//!
//! Sampling is explicitly a SAMPLED peak, not a continuous peak: calls sit at
//! fixed workload phase boundaries (wild/phase: every 100k ops), large-wave
//! boundaries (large: after the 1 GiB fill and every 1000 replacements),
//! grow/fill peaks (`grow_fixed`, `grow_mix`), live peaks (`free_all`, before
//! any free) and once after the wall timer stops. The `/proc/self/smaps` read
//! is far too heavy per-op, so no per-operation sampling exists; and because
//! the read runs inside the timed region it perturbs `wall_ns` of the runs it
//! is enabled on — the driver enables it only on repetition 1 (one snapshot
//! run per cell, the paired ratio uses all 8 reps), and the same call sites
//! fire for every arm, so the bias is uniform across arms.
//!
//! JSON summary (one line): only VMAs with `Rss > 0`; fields `version`,
//! `anon_huge_pages_total_kib`, `rss_total_kib`, `vma_count` (resident VMAs),
//! `top_vmas`: first N=8 largest by Rss as `[start_end, size_kib, rss_kib,
//! anon_huge_kib]` with the kernel-style hex `start-end` address range string
//! (measurement output, integers-as-hex; path names are intentionally omitted
//! to keep the artifact private and small).

use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::sync::OnceLock;

static SAMPLING_NS: AtomicU64 = AtomicU64::new(0);

/// Top-N resident VMAs kept in the summary.
const TOP_N: usize = 8;

/// Best sample so far: `(anon_huge_kib, json_line)`.
static BEST: OnceLock<Mutex<Option<(u64, String)>>> = OnceLock::new();

fn best() -> &'static Mutex<Option<(u64, String)>> {
    BEST.get_or_init(|| Mutex::new(None))
}

/// One resident VMA of the snapshot.
struct Vma {
    start: u64,
    end: u64,
    size_kib: u64,
    rss_kib: u64,
    anon_huge_kib: u64,
}

/// Parse `/proc/self/smaps`; returns the resident VMAs (`Rss > 0`) and the
/// total `AnonHugePages` in KiB. `None` off Linux or if the file is absent.
fn parse_smaps() -> Option<(Vec<Vma>, u64)> {
    let text = std::fs::read_to_string("/proc/self/smaps").ok()?;
    let mut vmas: Vec<Vma> = Vec::new();
    let mut cur: Option<Vma> = None;
    let mut total_anon_huge = 0u64;
    let close = |cur: &mut Option<Vma>, vmas: &mut Vec<Vma>| {
        if let Some(v) = cur.take() {
            if v.rss_kib > 0 {
                vmas.push(v);
            }
        }
    };
    for line in text.lines() {
        if let Some((range, _perm)) = line.split_once(' ') {
            // VMA header: "start-end perms offset dev inode [path]".
            if let Some((s, e)) = range.split_once('-') {
                if let (Ok(s), Ok(e)) = (u64::from_str_radix(s, 16), u64::from_str_radix(e, 16)) {
                    close(&mut cur, &mut vmas);
                    cur = Some(Vma {
                        start: s,
                        end: e,
                        size_kib: (e - s) >> 10,
                        rss_kib: 0,
                        anon_huge_kib: 0,
                    });
                    continue;
                }
            }
        }
        let (key, val) = line.split_once(':')?;
        let kib = val.split_whitespace().next()?.parse::<u64>().unwrap_or(0);
        let Some(v) = cur.as_mut() else { continue };
        if key == "Rss" {
            v.rss_kib = kib;
        } else if key == "AnonHugePages" {
            v.anon_huge_kib = kib;
            total_anon_huge += kib;
        }
    }
    close(&mut cur, &mut vmas);
    Some((vmas, total_anon_huge))
}

/// Render the one-line JSON summary for a parsed snapshot.
fn json_line(vmas: &[Vma], anon_huge_kib: u64) -> String {
    let rss_total: u64 = vmas.iter().map(|v| v.rss_kib).sum();
    let mut top: Vec<&Vma> = vmas.iter().collect();
    top.sort_by(|a, b| b.rss_kib.cmp(&a.rss_kib).then(b.start.cmp(&a.start)));
    top.truncate(TOP_N);
    let tv: Vec<String> = top
        .iter()
        .map(|v| {
            format!(
                "[\"{:x}-{:x}\",{},{},{}]",
                v.start, v.end, v.size_kib, v.rss_kib, v.anon_huge_kib
            )
        })
        .collect();
    format!(
        "{{\"version\":1,\"anon_huge_pages_total_kib\":{},\"rss_total_kib\":{},\"vma_count\":{},\"top_vmas\":[{}]}}",
        anon_huge_kib,
        rss_total,
        vmas.len(),
        tv.join(",")
    )
}

/// Take one sample at a sampler call site. Returns `true` ONLY when capture
/// mode (`G1_SMAPS_SNAPSHOT=1`) is on and the `/proc/self/smaps` read/parse
/// failed: in that case NO value at this sampling point is available to the
/// unified sampler, so neither the peak atomic nor the snapshot may be
/// updated from a different sampling point (e.g. the `smaps_rollup` rollup —
/// that would make `anon_huge_peak` and the snapshot selection disagree).
/// The caller records the failure in the per-run `smaps_errors` counter.
///
/// - With `G1_SMAPS_SNAPSHOT=1` (rep 1) and a successful parse: parse
///   `/proc/self/smaps` once, use its total AnonHugePages (in bytes) for BOTH
///   the peak atomic and the best-snapshot comparison; returns `false`.
/// - With capture on but the read/parse failing: return `true` (no update).
/// - Without capture: read `/proc/self/smaps_rollup` once and update the peak
///   atomic from it; returns `false`.
pub(crate) fn sample() -> bool {
    let t = std::time::Instant::now();
    let failed = sample_impl();
    SAMPLING_NS.fetch_add(t.elapsed().as_nanos() as u64, Ordering::Relaxed);
    failed
}

/// `(ns per op without the sampler, raw ns per op, sampler ns inside the timed region)`. Call right after the timer stops, before
/// the post-timer sample. The sampler reads `/proc/self/smaps`, whose cost depends on how the arm maps its memory (4 KiB PTEs
/// against huge PMDs), so it is NOT a uniform bias across arms: it is harness time and is excluded from `ns_per_op`.
pub(crate) fn per_op(wall_ns: u128, ops: u64) -> (f64, f64, u128) {
    let s = u128::from(SAMPLING_NS.load(Ordering::Relaxed));
    let per = |ns: u128| ns as f64 / ops as f64;
    (per(wall_ns.saturating_sub(s)), per(wall_ns), s)
}

fn sample_impl() -> bool {
    if std::env::var_os("G1_SMAPS_SNAPSHOT").is_none() {
        super::metrics::observe_anon_huge_peak(super::metrics::anon_huge_bytes());
        return false;
    }
    let Some((vmas, ah_kib)) = parse_smaps() else {
        // Read/parse failure in capture mode: this sampling point produced no
        // value, so skip BOTH the peak and the snapshot (caller counts it).
        return true;
    };
    let bytes = ah_kib * 1024;
    super::metrics::observe_anon_huge_peak(bytes);
    let mut best = match best().lock() {
        Ok(b) => b,
        Err(_) => return false,
    };
    if best
        .as_ref()
        .is_some_and(|(prev_kib, _)| bytes <= prev_kib * 1024)
    {
        return false;
    }
    *best = Some((ah_kib, json_line(&vmas, ah_kib)));
    false
}

/// End of run: write the stored best-sample line to `G1_SMAPS_OUT` (one JSON
/// line) and echo it as `SMAPS_JSON <json>` on stderr. No-op without
/// `G1_SMAPS_SNAPSHOT=1` or when no sample was taken.
pub(crate) fn write_out() {
    if std::env::var_os("G1_SMAPS_SNAPSHOT").is_none() {
        return;
    }
    let json = best().lock().ok().and_then(|b| b.clone()).map(|(_, j)| j);
    let Some(json) = json else {
        eprintln!("g1_wild_judge: G1_SMAPS_SNAPSHOT=1 but no smaps sample was taken");
        return;
    };
    eprintln!("SMAPS_JSON {json}");
    if let Some(path) = std::env::var_os("G1_SMAPS_OUT") {
        if let Err(e) = std::fs::write(&path, format!("{json}\n")) {
            eprintln!(
                "g1_wild_judge: cannot write smaps snapshot to {}: {e}",
                path.to_string_lossy()
            );
        }
    }
}
