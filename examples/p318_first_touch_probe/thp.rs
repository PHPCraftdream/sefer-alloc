//! THP sysfs parsing contract for the p318 first-touch probe — the ONE
//! shared parsing definition that both this driver and the reducer mirror:
//!
//! 1. `raw`   = the exact trimmed contents of
//!    `/sys/kernel/mm/transparent_hugepage/enabled` (e.g.
//!    `always [madvise] never`).
//! 2. `mode`  = the bracketed `[...]` token extracted from `raw`.
//! 3. Valid iff a bracketed token exists AND the token is one of
//!    `madvise` | `always` | `never`. Anything else (no brackets, unknown
//!    token, unreadable file) is INVALID and the driver must fail with
//!    exit 2 BEFORE any measurement.
//!
//! Reducers must apply the identical contract to the reported
//! `thp_mode_raw` / `thp_mode` pair.

/// The parsed THP contract: exact sysfs string + extracted active mode.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ThpMode {
    /// Exact trimmed sysfs string, e.g. `always [madvise] never`.
    pub raw: String,
    /// Bracketed active token, one of `madvise` | `always` | `never`.
    pub mode: String,
}

impl ThpMode {
    /// THE shared parsing contract (driver and reducer mirror this):
    /// extract the `[...]` token from the raw sysfs string and accept only
    /// `madvise`, `always`, or `never`. Returns `None` on any violation.
    #[cfg_attr(not(target_os = "linux"), allow(dead_code))]
    pub fn parse(raw: &str) -> Option<ThpMode> {
        let raw = raw.trim();
        let open = raw.find('[')?;
        let close = raw.find(']')?;
        if close < open {
            return None;
        }
        let mode = &raw[open + 1..close];
        if matches!(mode, "madvise" | "always" | "never") {
            Some(ThpMode {
                raw: raw.to_string(),
                mode: mode.to_string(),
            })
        } else {
            None
        }
    }
}

/// Read + parse the live sysfs value through the shared contract.
/// Unreadable or off-Linux => `None` (driver then exits 2 pre-measurement).
#[cfg(target_os = "linux")]
pub fn active() -> Option<ThpMode> {
    let text = std::fs::read_to_string("/sys/kernel/mm/transparent_hugepage/enabled").ok()?;
    ThpMode::parse(&text)
}

#[cfg(not(target_os = "linux"))]
pub fn active() -> Option<ThpMode> {
    None
}
