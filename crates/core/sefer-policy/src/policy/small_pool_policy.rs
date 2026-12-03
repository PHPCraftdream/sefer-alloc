//! `SmallPoolPolicy` — the small-segment-pool configuration-policy axis.
//! The full rationale and measured gate-report citations live in
//! [`policy::profile`](super::profile).

/// The small-segment-pool axis: how aggressively to retain empty small
/// segments (`pool_segments` / `pool_byte_cap`) in exchange for avoiding
/// repeated OS reserve/release cycles under segment-boundary churn.
///
/// `#[non_exhaustive]` — a future round may add another measured small-pool
/// point without a breaking change.
#[cfg(feature = "alloc-decommit")]
#[non_exhaustive]
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash)]
pub enum SmallPoolPolicy {
    /// The fixed small-segment-pool config default: `(4 segments, 16 MiB)`.
    /// These baseline knobs stay 4 / 16 even under `production`, which since
    /// task #282 ships `small-pool-adaptive`: the pool's adaptive retention
    /// target may additionally grow (up to a 64 segments / 256 MiB ceiling)
    /// when a heap actually empties and regrows segments. This variant itself
    /// does not raise the static baseline knobs — but under `production` it
    /// does NOT cap total pool retention at 4 / 16 MiB: the adaptive target is
    /// bounded only by the independent `adaptive_pool_segments` /
    /// `adaptive_pool_byte_cap` knobs (and is forced to zero if a baseline
    /// knob is set to 0). Without `small-pool-adaptive`, no additional
    /// small-pool retention cost applies above what every existing
    /// deployment already pays at the baseline.
    Default,
    /// `(8 segments, 32 MiB)` — R27-3/R27-4's measured paired candidate.
    ///
    /// **Measured win, on a specific workload shape.** R27-4's single-
    /// threaded, single-shot 1024 B batch-120 churn-with-teardown workload
    /// showed ~22 % lower elapsed time and 9→0 decommit syscalls/run
    /// (`docs/perf/R27_4_REAL_DEFAULT_AB_GATE.md`), at a disclosed ~+8
    /// MiB/heap non-decaying committed-retention cost
    /// (`docs/perf/R27_3_POOL_RETENTION_GATE.md`). These figures were
    /// measured under the historical fixed-cap configuration (baseline
    /// capped at 8 / 32 MiB with no adaptive retention). Under the
    /// `small-pool-adaptive` feature — in `production` since task #282 —
    /// this variant's 8 / 32 values remain baseline-only, and the adaptive
    /// ceiling stays INDEPENDENTLY at 64 segments / 256 MiB unless the
    /// caller supplies explicit adaptive config (`Profile` itself never
    /// sets adaptive knobs); the ~+8 MiB/heap cost therefore does NOT cap
    /// total retention under that feature.
    ///
    /// **Does not generalize to every concurrent shape.** R31-2 (task
    /// #465) swept this exact cap (and 16, and 32) through an 8-thread,
    /// mixed-object-size, continuous-churn server-shaped workload and found
    /// **no reproducible mechanism change at any cap up to 32**
    /// (`decommit_calls_total` bit-identical — 40 — across every cap and
    /// every one of 320 process launches; wall-clock showed no
    /// statistically significant difference at a tight ≈4-5 % minimum-
    /// detectable-effect — `docs/perf/R31_2_POOL_CAP_THRESHOLD_SWEEP_GATE.md`).
    /// This does not invalidate R27-4's original single-threaded finding —
    /// it is a different workload shape — but the win here is
    /// workload-shape-dependent: it applies where segment-boundary churn on
    /// a single heap is the actual bottleneck, not universally to any
    /// multi-threaded server workload.
    Throughput,
}
