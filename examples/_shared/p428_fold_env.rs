// P428 (task #413) shared pure classifier for the judge-only
// `WJ_FREE_ORDER_FOLD` env value. `include!`d verbatim (plain `//` comments
// — `include!` cannot carry `//!` inner docs) by the judge's
// `slow_path_diag` module (which owns the process-once `OnceLock`
// resolution at judge startup) and by `tests/p461_flush_ablation.rs` (the
// fail-closed parsing oracle), so the judge and its test exercise the SAME
// mapping without any allocator-side env hook.
//
// Semantics (task #413): ABSENT and `1` both enable the symmetric
// free-order fold (value `1` = ON) on ALL arms; exactly `0` disables it
// (value `0` = OFF, the all-arm fast read-flag-and-return path); every
// other value — including non-Unicode raw bytes, which is why the input is
// `&OsStr` and never round-tripped through `std::env::var` — is INVALID
// (value `2`) and fails closed at the judge's startup gate, BEFORE any
// measurement.

/// Pure classifier of one raw `WJ_FREE_ORDER_FOLD` value (`None` =
/// absent): absent or exactly `1` → `1` (ON), exactly `0` → `0` (OFF),
/// anything else → `2` (INVALID → fail closed). `pub(crate)`: visible to
/// the test-side wrapping module; still crate-private in the judge.
pub(crate) fn classify_free_order_fold_env(value: Option<&std::ffi::OsStr>) -> u8 {
    match value {
        // Absent = fold ON, per the task semantics (same default as `1`).
        None => 1,
        Some(v) if v == std::ffi::OsStr::new("0") => 0,
        Some(v) if v == std::ffi::OsStr::new("1") => 1,
        // Any other value — including non-Unicode bytes — is invalid.
        Some(_) => 2,
    }
}
