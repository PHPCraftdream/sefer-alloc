//! P597 Stage-0 diagnostic snapshots for the G1 wild judge.
#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
use super::{Arm, SEFER};

#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
pub type Snapshot = (u64, u64, u64, u64, u64, u64, u64, u64);

#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
pub fn begin(arm: Arm) -> Option<Snapshot> {
    matches!(arm, Arm::Sefer).then(|| SEFER.dbg_p597_fd_counts())
}

#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
/// P371 slow-path delta for the P597 activation oracle (`enabled.rs` passes
/// the same `slow_path_diag::finish` result the report publishes).
pub fn finish(
    _arm: Arm,
    scenario: &str,
    pre: Option<Snapshot>,
    slow_delta: Option<[u64; 13]>,
) -> String {
    let Some(before) = pre else {
        return String::new();
    };
    let after = SEFER.dbg_p597_fd_counts();
    let die = |what: &str| {
        eprintln!("P597 activation oracle failed: {what}");
        std::process::exit(2);
    };
    let sub = |what: u64, b: u64| -> u64 {
        what.checked_sub(b).unwrap_or_else(|| {
            eprintln!("P597 oracle counter decreased");
            std::process::exit(2)
        })
    };
    let own_small_frees = sub(after.0, before.0);
    let direct_frees = sub(after.1, before.1);
    let fd_links = sub(after.2, before.2);
    let fd_pending_hits = sub(after.3, before.3);
    let fd_scalar_allocs = sub(after.4, before.4);
    let registry_magazine_pushes = sub(after.5, before.5);
    let directory_sets = sub(after.6, before.6);
    let directory_clears = sub(after.7, before.7);
    if direct_frees > own_small_frees {
        die("P597 oracle numerator exceeds own-small-free denominator");
    }
    let own_small_free_share = direct_frees as f64 / own_small_frees as f64;
    // Fail-closed P597 activation conditions (all scenarios, incl. `large`).
    if own_small_frees == 0 {
        die("own_small_frees == 0 (large included: no own-small frees is a failure, never faked)");
    }
    if direct_frees == 0 {
        die("fd_frees == 0");
    }
    if own_small_free_share < 0.99 {
        die("fd_frees/own_small_frees < 0.99");
    }
    if registry_magazine_pushes != 0 {
        die("registry_magazine_pushes != 0");
    }
    #[cfg(p597_fd)]
    if fd_pending_hits + fd_scalar_allocs == 0 {
        die("fd-b requires fd_pending_hits + fd_scalar_allocs > 0");
    }
    #[cfg(p597_fd_mag)]
    {
        let magazine_cursor_events = slow_delta
            .map(|d| d[4] + d[5] + d[7] + d[8] + d[11])
            .unwrap_or(0);
        if magazine_cursor_events == 0 {
            die("fd-a requires magazine_cursor_events > 0");
        }
    }
    let (slow_find_segment_calls, magazine_cursor_events) = match slow_delta {
        Some(d) => (
            d[0].to_string(),
            (d[4] + d[5] + d[7] + d[8] + d[11]).to_string(),
        ),
        None => ("null".to_string(), "null".to_string()),
    };
    #[cfg(p597_fd)]
    let arm_identity = "fd-b";
    #[cfg(p597_fd_mag)]
    let arm_identity = "fd-a";
    #[cfg(p597_fd)]
    let oracle_contract = "fd-b: HeapCore::alloc special branch consumes P597 pending entries and residual magazine, then scalar alloc_with_class; requires fd_frees >= 99% of own_small_frees, zero registry_magazine_pushes, and fd_pending_hits + fd_scalar_allocs > 0; the P371 magazine-total gate is skipped under fd-b (the special branch does not refill magazines) while the growth slow-find guard and all counter-delta fail-closed checks stay active";
    #[cfg(p597_fd_mag)]
    let oracle_contract = "fd-a: ordinary magazine allocation/refill with direct free path recording P597 frees; requires fd_frees >= 99% of own_small_frees, zero registry_magazine_pushes, and magazine_cursor_events (slow counters 4+5+7+8+11) > 0; all P371 checks and counter-delta fail-closed checks stay active";
    format!(
        ",\"p597_activation_oracle\":{{\"cfg_active\":true,\"compiled_marker\":true,\"arm_identity\":\"{arm_identity}\",\"scenario\":\"{scenario}\",\"own_small_frees\":{own_small_frees},\"fd_frees\":{direct_frees},\"own_small_free_share\":{own_small_free_share},\"registry_magazine_pushes\":{registry_magazine_pushes},\"fd_links\":{fd_links},\"fd_pending_hits\":{fd_pending_hits},\"fd_scalar_allocs\":{fd_scalar_allocs},\"directory_sets\":{directory_sets},\"directory_clears\":{directory_clears},\"slow_find_segment_calls\":{slow_find_segment_calls},\"magazine_cursor_events\":{magazine_cursor_events},\"oracle_contract\":{oracle_contract:?},\"oracle_pass\":true}}"
    )
}

#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
pub fn append(
    os: String,
    arm: Arm,
    scenario: &str,
    pre: Option<Snapshot>,
    slow_delta: Option<[u64; 13]>,
) -> String {
    format!("{os}{}", finish(arm, scenario, pre, slow_delta))
}

#[cfg(not(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
)))]
pub fn append(
    os: String,
    arm: super::Arm,
    _scenario: &str,
    pre: Option<()>,
    _slow_delta: Option<[u64; 13]>,
) -> String {
    format!("{os}{}", finish(arm, pre))
}

#[cfg(not(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
)))]
pub fn begin(_: super::Arm) -> Option<()> {
    None
}
#[cfg(not(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
)))]
pub fn finish(_: super::Arm, _: Option<()>) -> String {
    String::new()
}
