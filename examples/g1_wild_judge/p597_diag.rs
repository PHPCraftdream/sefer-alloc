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
pub fn finish(_arm: Arm, pre: Option<Snapshot>) -> String {
    let Some(before) = pre else {
        return String::new();
    };
    let after = SEFER.dbg_p597_fd_counts();
    let own_small_frees = after.0.checked_sub(before.0).unwrap_or_else(|| {
        eprintln!("P597 oracle counter decreased");
        std::process::exit(2)
    });
    let direct_frees = after.1.checked_sub(before.1).unwrap_or_else(|| {
        eprintln!("P597 oracle counter decreased");
        std::process::exit(2)
    });
    if direct_frees > own_small_frees {
        eprintln!("P597 oracle numerator exceeds own-small-free denominator");
        std::process::exit(2);
    }
    let directory_sets = after.6.checked_sub(before.6).unwrap_or_else(|| {
        eprintln!("P597 oracle counter decreased");
        std::process::exit(2)
    });
    let directory_clears = after.7.checked_sub(before.7).unwrap_or_else(|| {
        eprintln!("P597 oracle counter decreased");
        std::process::exit(2)
    });
    let own_small_free_share = direct_frees as f64 / own_small_frees as f64;
    format!(
        ",\"p597_activation_oracle\":{{\"cfg_active\":true,\"compiled_marker\":true,\"own_small_frees\":{own_small_frees},\"fd_frees\":{direct_frees},\"registry_magazine_pushes\":{},\"fd_links\":{},\"fd_pending_hits\":{},\"fd_scalar_allocs\":{},\"directory_sets\":{directory_sets},\"directory_clears\":{directory_clears},\"own_small_free_share\":{own_small_free_share}}}",
        after.5.checked_sub(before.5).unwrap_or_else(|| {
            eprintln!("P597 oracle counter decreased");
            std::process::exit(2)
        }),
        after.2.checked_sub(before.2).unwrap_or_else(|| {
            eprintln!("P597 oracle counter decreased");
            std::process::exit(2)
        }),
        after.3.checked_sub(before.3).unwrap_or_else(|| {
            eprintln!("P597 oracle counter decreased");
            std::process::exit(2)
        }),
        after.4.checked_sub(before.4).unwrap_or_else(|| {
            eprintln!("P597 oracle counter decreased");
            std::process::exit(2)
        })
    )
}

#[cfg(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
))]
pub fn append(os: String, arm: Arm, pre: Option<Snapshot>) -> String {
    format!("{os}{}", finish(arm, pre))
}

#[cfg(not(all(
    any(p597_fd, p597_fd_mag),
    feature = "internals",
    feature = "bench-internals"
)))]
pub fn append(os: String, arm: super::Arm, pre: Option<()>) -> String {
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
