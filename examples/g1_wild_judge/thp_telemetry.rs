pub type FreshAdviceSnapshot = [[u64; 2]; 2];

#[cfg(feature = "bench-internals")]
pub fn fresh_advice_snapshot() -> FreshAdviceSnapshot {
    sefer_alloc::AllocCore::dbg_thp_fresh_advice_telemetry()
}

/// Capture the pre-workload telemetry snapshot immediately before timing
/// (RM arms, the task-#353 `sefer_noadv` / `sefer_off` arms and the
/// task-#410 `sefer_rmmin1` arm).
pub fn fresh_advice_start(arm: super::Arm) -> Option<FreshAdviceSnapshot> {
    #[cfg(feature = "bench-internals")]
    {
        if telemetry_arm(arm) {
            return Some(fresh_advice_snapshot());
        }
    }
    let _ = arm;
    None
}

/// The arms that append `fresh_advice_telemetry` (null without
/// `bench-internals`): the RM arms, the task-#353 `sefer_noadv` /
/// `sefer_off` arms and the task-#410 `sefer_rmmin1` arm (rmmin IS
/// telemetry-covered; it deliberately carries NO `thp_config`).
fn telemetry_arm(arm: super::Arm) -> bool {
    matches!(
        arm,
        super::Arm::SeferRm1
            | super::Arm::SeferRm4
            | super::Arm::SeferRmmin1
            | super::Arm::SeferNoadv
            | super::Arm::SeferOff
    )
}

/// Produce the telemetry value after the scenario timer has stopped.
/// Per-arm oracle, see [`FreshAdviceOracle`].
pub fn fresh_advice_finish(arm: super::Arm, pre: Option<FreshAdviceSnapshot>) -> String {
    if !telemetry_arm(arm) {
        return String::new();
    }
    // Fail-closed arm mapping: every telemetry arm is matched explicitly and
    // the default (any arm we forgot to reason about) falls back to the
    // STRICTEST oracle (`Off`), never to a permissive one.
    let oracle = match arm {
        super::Arm::SeferOff => FreshAdviceOracle::Off,
        // rmmin1 keeps the shipped `Both` origins + 8 MiB global Alloc
        // minimum, so Alloc-origin advice is legitimate on its guard runs.
        super::Arm::SeferRmmin1 => FreshAdviceOracle::BothOrigins,
        // rm1/rm4/noadv are ReallocMove-only origin filters: the historical
        // oracle (alloc attempts == 0) is preserved exactly.
        super::Arm::SeferRm1 | super::Arm::SeferRm4 | super::Arm::SeferNoadv => {
            FreshAdviceOracle::AllocForbidden
        }
        // Telemetry arms are exhausted above; anything else fails closed.
        _ => FreshAdviceOracle::Off,
    };
    #[cfg(feature = "bench-internals")]
    {
        let post = fresh_advice_snapshot();
        match pre {
            Some(before) => match fresh_advice_json(before, post, oracle) {
                Ok(json) => json,
                Err(error) => super::super::thp_die(&error),
            },
            None => super::super::thp_die("fresh_advice_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = (pre, oracle);
        "null".to_string()
    }
}

/// Per-arm fresh-advice attempt oracle. Attempt-count rules only; every
/// variant still requires per-counter monotonicity (checked subtraction in
/// [`fresh_advice_json`]).
enum FreshAdviceOracle {
    /// rm1/rm4/noadv: ReallocMove-only origins, Alloc-origin advice must never
    /// fire (alloc attempts == 0). This is the P350/P353-era oracle,
    /// byte-for-byte unchanged.
    AllocForbidden,
    /// `sefer_off`: Large-THP off — nothing may advise at all (alloc and
    /// realloc_move attempts both == 0).
    Off,
    /// `sefer_rmmin1`: the arm only overrides
    /// `huge_page_realloc_min_bytes`; mode/extent/origins stay the shipped
    /// defaults (`Both`, 8 MiB global Alloc minimum). G1 guard scenarios
    /// `large` / `large_dense` can therefore allocate eligible Alloc-origin
    /// blocks inside the timed window; forbidding alloc attempts here would
    /// wrongly die before the JSON is emitted. Alloc attempts are REPORTED,
    /// not forbidden. Deliberately NO realloc_move attempt-count rule in this
    /// function: the x2 exact-1 ReallocMove activation oracle lives in
    /// `realloc_diag::rm1_activation_oracle` (chain-specific; a
    /// realloc_move-count rule here would misfire on the guard scenarios,
    /// where a fresh-advice activation count is not deterministic).
    BothOrigins,
}

#[cfg(feature = "bench-internals")]
fn fresh_advice_json(
    pre: FreshAdviceSnapshot,
    post: FreshAdviceSnapshot,
    oracle: FreshAdviceOracle,
) -> Result<String, String> {
    let delta = |origin: usize, field: usize, label: &str| {
        post[origin][field]
            .checked_sub(pre[origin][field])
            .ok_or_else(|| format!("fresh_advice_telemetry: {label} counter decreased"))
    };
    let alloc_attempts = delta(0, 0, "alloc.attempts")?;
    let alloc_bytes = delta(0, 1, "alloc.submitted_bytes")?;
    let move_attempts = delta(1, 0, "realloc_move.attempts")?;
    let move_bytes = delta(1, 1, "realloc_move.submitted_bytes")?;
    // Old RM/noadv/off oracle (alloc_attempts == 0) is kept for the arms
    // whose origin filter excludes Alloc; rmmin1 is exempted above.
    if matches!(
        oracle,
        FreshAdviceOracle::AllocForbidden | FreshAdviceOracle::Off
    ) && alloc_attempts != 0
    {
        return Err(format!(
            "fresh_advice_telemetry: alloc attempts must be 0, got {alloc_attempts}"
        ));
    }
    if matches!(oracle, FreshAdviceOracle::Off) && move_attempts != 0 {
        return Err(format!(
            "fresh_advice_telemetry: realloc_move attempts must be 0, got {move_attempts}"
        ));
    }
    Ok(format!(
        r#"{{"alloc":{{"attempts":{alloc_attempts},"submitted_bytes":{alloc_bytes}}},"realloc_move":{{"attempts":{move_attempts},"submitted_bytes":{move_bytes}}}}}"#
    ))
}

/// Task #358 Auto telemetry: all three reader snapshots taken together as one
/// pre-workload baseline (fresh advice by origin, per-group control
/// selections/observations, per-group learning states + counters). Captured
/// immediately before timing, BEFORE the first allocator call of the run.
pub type AutoTelemetrySnapshot = (FreshAdviceSnapshot, [[u64; 8]; 6], [[u64; 5]; 6]);

#[cfg(feature = "bench-internals")]
pub fn auto_telemetry_snapshot() -> AutoTelemetrySnapshot {
    (
        fresh_advice_snapshot(),
        sefer_alloc::AllocCore::dbg_thp_control_telemetry(),
        sefer_alloc::AllocCore::dbg_thp_learning_telemetry(),
    )
}

/// The arms that append `auto_telemetry` (task #358): ONLY the two Auto arms.
/// `sefer_usable8` runs Always and deliberately carries no Auto telemetry;
/// the RM/noadv/off arms keep their existing `fresh_advice_telemetry` shape.
fn auto_telemetry_arm(arm: super::Arm) -> bool {
    matches!(arm, super::Arm::SeferAuto2 | super::Arm::SeferAuto4)
}

/// Capture the pre-workload Auto telemetry snapshot immediately before timing.
pub fn auto_telemetry_start(arm: super::Arm) -> Option<AutoTelemetrySnapshot> {
    #[cfg(feature = "bench-internals")]
    {
        if auto_telemetry_arm(arm) {
            return Some(auto_telemetry_snapshot());
        }
    }
    let _ = arm;
    None
}

/// Produce the `auto_telemetry` value after the scenario timer has stopped.
/// `"null"` without `bench-internals`; `Err` (exit 2 upstream) only on a
/// counter that DECREASED (genuine anomaly). Never requires the Auto arms to
/// have scored any controls, valid observations or advice attempts during the
/// run — an Auto run may legitimately advise nothing and sample nothing.
pub fn auto_telemetry_finish(arm: super::Arm, pre: Option<AutoTelemetrySnapshot>) -> String {
    if !auto_telemetry_arm(arm) {
        return String::new();
    }
    #[cfg(feature = "bench-internals")]
    {
        let post = auto_telemetry_snapshot();
        match pre {
            Some(before) => match auto_telemetry_json(before, post) {
                Ok(json) => json,
                Err(error) => super::super::thp_die(&error),
            },
            None => super::super::thp_die("auto_telemetry snapshot unavailable"),
        }
    }
    #[cfg(not(feature = "bench-internals"))]
    {
        let _ = (pre, arm);
        "null".to_string()
    }
}

/// Checked delta for a genuinely MONOTONE counter (a decrease is an anomaly).
#[cfg(feature = "bench-internals")]
fn monotone_delta(name: &str, post: u64, pre: u64) -> Result<u64, String> {
    post.checked_sub(pre)
        .ok_or_else(|| format!("auto_telemetry: {name} counter decreased ({pre} -> {post})"))
}

#[cfg(feature = "bench-internals")]
fn auto_telemetry_json(
    pre: AutoTelemetrySnapshot,
    post: AutoTelemetrySnapshot,
) -> Result<String, String> {
    // 1) Fresh-advice attempts and submitted bytes by origin (monotone
    //    counters): the JSON must let a reader recover how many advice
    //    attempts and how many submitted bytes each origin issued. No
    //    hard-coded positive minimum: zero attempts is a legal run.
    let (pre_adv, post_adv) = (pre.0, post.0);
    let adv_delta = |origin: usize, field: usize, label: &str| -> Result<u64, String> {
        monotone_delta(label, post_adv[origin][field], pre_adv[origin][field])
    };
    let origin_json = |origin: usize| -> Result<String, String> {
        let attempts = adv_delta(origin, 0, "attempts")?;
        let bytes = adv_delta(origin, 1, "submitted_bytes")?;
        Ok(format!(
            r#"{{"attempts":{attempts},"submitted_bytes":{bytes}}}"#
        ))
    };
    let alloc_json = origin_json(0)?;
    let move_json = origin_json(1)?;

    // 2) Control telemetry per size group. ALL eight columns are monotone
    //    counters -> deltas. Columns 0..=5 are the selection/invalidation/
    //    error counters; columns 6 (resident pages) and 7 (sampled pages)
    //    are also cumulative counters — `note_valid_observation` calls
    //    `note_group_counter(..., resident_pages / sampled_pages)`, which is
    //    a `fetch_add` (process-lifetime totals, not page gauges) — so they
    //    get the same checked-subtraction delta treatment.
    let mut control_groups = String::new();
    for g in 0..6 {
        if g > 0 {
            control_groups.push(',');
        }
        let mut cols = [0u64; 8];
        for (f, c) in cols.iter_mut().enumerate() {
            *c = monotone_delta("control", post.1[g][f], pre.1[g][f])?;
        }
        control_groups.push_str(&format!(
            "[{},{},{},{},{},{},{},{}]",
            cols[0], cols[1], cols[2], cols[3], cols[4], cols[5], cols[6], cols[7],
        ));
    }

    // 3) Learning telemetry per size group. Columns 0 (empty state e), 1
    //    (m) and 2 (learned share) are ESTIMATOR STATES, not monotone
    //    counters -> published as raw before/after pairs; columns 3 (applied)
    //    and 4 (dropped) are monotone counters -> deltas.
    let mut learning_groups = String::new();
    for g in 0..6 {
        if g > 0 {
            learning_groups.push(',');
        }
        let applied = monotone_delta("learning.applied", post.2[g][3], pre.2[g][3])?;
        let dropped = monotone_delta("learning.dropped", post.2[g][4], pre.2[g][4])?;
        learning_groups.push_str(&format!(
            "[[{},{}],[{},{}],[{},{}],{},{}]",
            pre.2[g][0],
            post.2[g][0],
            pre.2[g][1],
            post.2[g][1],
            pre.2[g][2],
            post.2[g][2],
            applied,
            dropped,
        ));
    }
    Ok(format!(
        concat!(
            r#"{{"advice":{{"alloc":{alloc_json},"realloc_move":{move_json}}},"#,
            r#""control_by_group":[{control_groups}],"#,
            r#""learning_by_group":[{learning_groups}]}}"#
        ),
        alloc_json = alloc_json,
        move_json = move_json,
        control_groups = control_groups,
        learning_groups = learning_groups,
    ))
}
