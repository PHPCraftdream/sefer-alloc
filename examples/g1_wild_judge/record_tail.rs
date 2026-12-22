//! Final record emission for the judge run — appended diagnostic suffixes
//! (tail/phase/P496), the RESULT JSON line, the smaps snapshot flush and the
//! peak-RSS safety gate. Moved verbatim out of `enabled.rs` (structure-limit
//! split); byte-identical stdout/stderr and exit behavior.

use super::arm_gates::thp_die;
use super::run::Run;
use super::{p496_route_diag, p622_d0_diag, phase_diag, smaps, tail_diag, RSS_LIMIT};

#[allow(clippy::too_many_arguments)]
pub(super) fn print_record(
    os: String,
    a: &[String],
    seed: u64,
    scale: f64,
    run: &Run,
    m: proc_memstat::MemStat,
    ns: f64,
    ns_raw: f64,
    sampling_in_timer_ns: u128,
    p389_active: bool,
    p448_on: bool,
    p496_on: bool,
    p455_phase_json: String,
    peak_rss_json: String,
) {
    // P404: appended tail_* keys only (empty string = diagnostic off, JSON
    // bytes unchanged); the four tail_* fields are JSON null off Linux.
    let tail_json = tail_diag::finish_json();
    // Task #389: appended phase_deltas key only (empty string = diagnostic
    // off, JSON bytes unchanged); null off Linux when explicitly enabled.
    // Task #389: phase_deltas is suppressed while P448 or P496 is active.
    let phase_json = if phase_diag::PHASE_DIAG && !p448_on && !p496_on {
        phase_diag::finish_json(p389_active)
    } else {
        String::new()
    };
    // Task #555 (P622 D0): appended p622_d0 key only (empty string = capture
    // inactive, JSON bytes unchanged — the `WJ_P622_D0_DIAG` gate lives in
    // `p622_d0_diag::ACTIVE`). Requires the P389 phase diagnostic to be
    // active for this run and P448/P496 to be off (same exclusivity as
    // phase_deltas). Emitted immediately after phase_deltas in key order.
    let p622_json = if p622_d0_diag::ACTIVE && !p448_on && !p496_on {
        p622_d0_diag::finish_json(p389_active)
    } else {
        String::new()
    };
    // P496 route and root marker are emitted once by json_suffix.
    let p496_json = p496_route_diag::json_suffix(&a[1]);
    if p496_on
        && (!p496_json.contains("\"p496_route\":")
            || !p496_json.contains("\"p496_diagnostic_only\":true"))
    {
        thp_die("P496 diagnostic active but finished suffix lacks route key or root marker");
    }
    let os = format!("{os}{p496_json}");
    // P496: the route observer runs inside this timer, so latency is JSON null (P463 is exclusive).
    let (ns_json, ns_raw_json) = if p496_on {
        if !p455_phase_json.is_empty() {
            thp_die("P463 and P496 diagnostic modes are mutually exclusive");
        }
        ("null".to_string(), "null".to_string())
    } else {
        (format!("{ns:.3}"), format!("{ns_raw:.3}"))
    };
    println!(
        "{{\"scenario\":\"{}\",\"arm\":\"{}\",\"seed\":{seed},\"scale\":{scale},\"ops\":{},\"ns_per_op\":{ns_json},\"peak_rss\":{},\"end_rss\":{},\"checksum\":{},\"smaps_errors\":{},\"sampling_ns\":{sampling_in_timer_ns},\"ns_per_op_raw\":{ns_raw_json}{os}{tail_json}{phase_json}{p622_json}{p455_phase_json}}}",
        a[1],
        a[2],
        run.ops,
        peak_rss_json,
        m.rss,
        run.sum,
        run.smaps_errors
    );
    // P316: flush the best sampled smaps snapshot (timer already stopped);
    // no-op unless `G1_SMAPS_SNAPSHOT=1` (driver sets it on repetition 1 only).
    smaps::write_out();
    // RSS-limit safety gate only when a sample EXISTS: `None` must not map
    // to 0 and pass.
    if let Some(peak_rss) = m.peak_rss {
        if peak_rss > RSS_LIMIT {
            eprintln!("peak RSS {peak_rss} exceeds limit {RSS_LIMIT}");
            std::process::exit(2);
        }
    }
}
