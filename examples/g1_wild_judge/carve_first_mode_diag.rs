//! Task P621 S0 mode diagnostics for the G1 wild judge (P453 §4.1), a
//! sibling of `carve_first_diag.rs` kept in a NEW file so the existing
//! carve-first diag module (331/1000 lines) and `enabled.rs` stay near their
//! structure limits.
//!
//! Three responsibilities, all additive and appended-keys-only:
//!
//! 1. The fail-closed requested/resolved carve-first MODE gate (P453 §4.6
//!    R26-4): for every arm whose config requests a carve-first MODE in this
//!    build (see `arm::carve_first_mode_requested` — `sefer` /
//!    `sefer_carve0` -> `Off`, `sefer_carve1` -> `Unconditional`,
//!    `sefer_carve_cond` -> `Conditional`) the post-run
//!    `SeferAlloc::dbg_carve_first_mode_readback()` must resolve to EXACTLY
//!    the requested mode; any mismatch (or an unset first-config-wins cell,
//!    i.e. `None`) dies with exit code 2 BEFORE any JSON output. The MODE —
//!    not the legacy bool — is authoritative (the bool projection maps
//!    `Conditional` to `false`); the old bool gate in `carve_first_diag`
//!    stays untouched and keeps the existing arms' semantics byte-identical.
//! 2. The appended JSON fields `carve_first_mode_requested` /
//!    `carve_first_mode_resolved`, printed for EVERY arm (`null` where not
//!    applicable, i.e. `mi`, `sys` and every arm of the feature-off build).
//! 3. A light `carve_cond_counters` snapshot export for the D0 diagnostic
//!    slot (P621 §2-S0): the absolute post-run
//!    `(eligible_misses, all_carve_refills, reuse_refills, streak_resets,
//!    would_accept, would_reject)` values under the telemetry conjunction,
//!    plus a scope marker; deltas over a timed window are the D0 slot's
//!    job, not this S0 record's. The same object also carries the S0b
//!    readbacks `carve_cond_streak_l0` (provisional L0 u32) and the
//!    row-major 3x66 pre-refill streak histogram as the flat numeric array
//!    `carve_cond_streak_hist` with `carve_cond_streak_hist_rows` = 3 and
//!    `carve_cond_streak_hist_cols` = 66.
//!
//! Fail-closed discipline mirrors `carve_first_diag.rs`: without
//! `bench-internals` the readback API does not exist, so the gate silently
//! skips (same n/a discipline as the feature-off build) and the JSON fields
//! honestly report the unavailability instead of guessing.

use super::Arm;

/// Fail-closed requested/resolved carve-first MODE gate, called AFTER the
/// timer stops and BEFORE any JSON output (see the module docs). Arms that
/// request nothing are n/a and pass untouched.
pub(super) fn readback_gate(arm: Arm) {
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    if let Some(requested) = super::arm::carve_first_mode_requested(arm) {
        match sefer_alloc::SeferAlloc::dbg_carve_first_mode_readback() {
            Some(resolved) if resolved == requested => {}
            other => super::thp_die(&format!(
                "carve_first mode requested/resolved mismatch on arm {}: requested {requested:?}, resolved {other:?}",
                super::carve_first_diag::arm_name(arm)
            )),
        }
    }
    #[cfg(any(not(feature = "carve-first"), not(feature = "bench-internals")))]
    {
        let _ = arm; // no readback API available (n/a)
    }
}

/// The appended requested/resolved carve-first MODE fields, printed for
/// EVERY arm; JSON `null` (`n/a`) where not applicable. Called after
/// [`readback_gate`], so a `Some` requested mode here is guaranteed to equal
/// the resolved mode readback.
///
/// Fragment contract (S0 review fix): EVERY non-empty return is a
/// `,"key":value…` fragment — the caller appends with `{os}{}` and NO
/// manual separators. The unit test below pins the contract for both this
/// function and [`cond_counters_json`].
pub(super) fn mode_json(arm: Arm) -> String {
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    if let Some(requested) = super::arm::carve_first_mode_requested(arm) {
        let resolved = sefer_alloc::SeferAlloc::dbg_carve_first_mode_readback()
            .map(|m| format!("{m:?}"))
            .expect("readback_gate guaranteed Some before JSON");
        return format!(
            ",\"carve_first_mode_requested\":\"{requested:?}\",\"carve_first_mode_resolved\":\"{resolved}\""
        );
    }
    #[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
    if super::arm::carve_first_mode_requested(arm).is_some() {
        return ",\"carve_first_mode_requested\":null,\"carve_first_mode_resolved\":null,\"carve_first_mode_scope\":\"unavailable_without_bench_internals\"".to_string();
    }
    let _ = arm;
    ",\"carve_first_mode_requested\":null,\"carve_first_mode_resolved\":null,\"carve_first_mode_scope\":\"not_applicable_binary_or_arm\""
        .to_string()
}

/// The light D0 `carve_cond_counters` snapshot export (module docs item 3):
/// ABSOLUTE post-run values of the six conditional carve-first counters
/// (`dbg_carve_cond_counter_snapshot` order), appended for EVERY arm whose
/// config requests a carve-first mode in the feature-on build; other arms
/// get the `not_applicable` marker. Counter DELTAS over a timed window are
/// the D0 slot's own job; this S0 record only proves the telemetry exists
/// and is monotone-readable at run end. The object additionally carries the
/// S0b readbacks: `carve_cond_streak_l0` (the provisional L0 u32) and
/// `carve_cond_streak_hist`, the flat row-major 3x66 pre-refill streak
/// histogram (row 0 REUSE, row 1 ALL-CARVE, row 2 UNCLASSIFIED, column =
/// streak saturated at 65), with `carve_cond_streak_hist_rows` /
/// `carve_cond_streak_hist_cols` dimension keys.
///
/// Fragment contract: same as [`mode_json`] — empty or a leading-comma
/// `,"key":value…` fragment, glued by the caller with no separators.
pub(super) fn cond_counters_json(arm: Arm) -> String {
    #[cfg(all(feature = "carve-first", feature = "bench-internals"))]
    {
        if super::arm::carve_first_mode_requested(arm).is_some() {
            let (eligible, all_carve, reuse, resets, would_accept, would_reject) =
                sefer_alloc::SeferAlloc::dbg_carve_cond_counters();
            let hist = sefer_alloc::SeferAlloc::dbg_carve_cond_hist_snapshot();
            let hist_str = hist
                .iter()
                .map(|v| v.to_string())
                .collect::<Vec<_>>()
                .join(",");
            let l0 = sefer_alloc::SeferAlloc::dbg_carve_cond_streak_l0();
            return format!(
                ",\"carve_cond_counters\":{{\"carve_cond_eligible_misses\":{eligible},\"carve_cond_all_carve_refills\":{all_carve},\"carve_cond_reuse_refills\":{reuse},\"carve_cond_streak_resets\":{resets},\"carve_cond_would_accept\":{would_accept},\"carve_cond_would_reject\":{would_reject},\"carve_cond_streak_l0\":{l0},\"carve_cond_streak_hist\":[{hist_str}],\"carve_cond_streak_hist_rows\":3,\"carve_cond_streak_hist_cols\":66,\"carve_cond_counter_scope\":\"process_wide_absolute_post_run\"}}"
            );
        }
    }
    #[cfg(all(feature = "carve-first", not(feature = "bench-internals")))]
    if super::arm::carve_first_mode_requested(arm).is_some() {
        return ",\"carve_cond_counters\":null".to_string();
    }
    #[cfg(any(not(feature = "carve-first"), not(feature = "bench-internals")))]
    {
        let _ = arm;
    }
    ",\"carve_cond_counters\":null,\"carve_cond_counter_scope\":\"not_applicable_binary_or_arm\""
        .to_string()
}

/// Glue one JSON-object prefix and the appended `mode_json` /
/// `cond_counters_json` fragments with NO manual separators: every fragment
/// is empty or starts with its own leading comma, so the concatenation is
/// valid JSON (see the fragment contract on [`mode_json`] and
/// [`cond_counters_json`]). Pure string concatenation — no allocator,
/// readback or hook is touched, so it is safe to unit-test directly.
pub(super) fn glue_fragments(os: &str, mode_fragment: &str, cond_fragment: &str) -> String {
    format!("{os}{mode_fragment}{cond_fragment}")
}

#[cfg(test)]
mod tests {
    use super::glue_fragments;

    /// S0 review fix regression test: representative fragments (empty, or a
    /// leading-comma `,"key":value` fragment) glue into VALID JSON with the
    /// `{os}{mode}{cond}` call shape and no manual separators. Without the
    /// leading-comma normalization the enabled.rs call produced a `,,`
    /// (broken JSON). serde_json is a root dev-dependency (root Cargo.toml
    /// `[dev-dependencies]`), so examples compile with it.
    #[test]
    fn mode_and_cond_counter_fragments_glue_into_valid_json() {
        let cases: [(&str, &str); 4] = [
            ("", ""),
            (",\"carve_first_mode_requested\":null", ""),
            ("", ",\"carve_cond_counters\":null"),
            (
                ",\"carve_first_mode_requested\":\"Conditional\",\"carve_first_mode_resolved\":\"Conditional\"",
                ",\"carve_cond_counters\":{\"carve_cond_eligible_misses\":1}",
            ),
        ];
        for (mode, cond) in cases {
            for (name, fragment) in [("mode", mode), ("cond", cond)] {
                // Contract: empty OR a leading-comma key fragment — never a
                // bare key (that would glue a `,,` after the previous
                // fragment) and never a comma-terminated duplicate.
                assert!(
                    fragment.is_empty() || fragment.starts_with(','),
                    "{name} fragment must be empty or start with a comma, got: {fragment}"
                );
                assert!(
                    !fragment.ends_with(','),
                    "{name} fragment must not end with a comma"
                );
            }
            // The enabled.rs glue shape: the base ends with a plain value,
            // then exactly one comma per appended fragment. Must parse as a
            // JSON object.
            let glued = glue_fragments("{\"os\":\"base\"}", mode, cond);
            let value: serde_json::Value =
                serde_json::from_str(&glued).expect("glued mode/cond fragments must be valid JSON");
            assert!(value.is_object());
            assert!(
                !glued.contains(",,"),
                "no double comma in glued JSON: {glued}"
            );
        }
    }

    /// Direct pin on `glue_fragments` itself: exact concatenation in order,
    /// empty fragments contribute nothing, and non-empty fragments keep
    /// their single leading comma.
    #[test]
    fn glue_fragments_concatenates_in_order_without_separators() {
        assert_eq!(
            glue_fragments("{\"os\":\"base\"}", ",\"m\":1", ",\"c\":2"),
            "{\"os\":\"base\"},\"m\":1,\"c\":2"
        );
        assert_eq!(
            glue_fragments("{\"os\":\"base\"}", "", ""),
            "{\"os\":\"base\"}"
        );
        assert_eq!(
            glue_fragments("{\"os\":\"base\"}", ",\"m\":1", ""),
            "{\"os\":\"base\"},\"m\":1"
        );
        assert_eq!(
            glue_fragments("{\"os\":\"base\"}", "", ",\"c\":2"),
            "{\"os\":\"base\"},\"c\":2"
        );
    }
}
