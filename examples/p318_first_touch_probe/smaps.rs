//! `/proc/self/smaps_rollup` reader for the p318 first-touch probe:
//! strict parses of `Rss:` and `AnonHugePages:` (kB). Missing file,
//! missing line, or unparseable value degrades to `None` (JSON null),
//! never a fake 0. Called at the timer boundaries only.

/// One boundary snapshot: `Rss` and `AnonHugePages` in kB.
#[derive(Clone, Copy, Default)]
pub struct SmapsSnap {
    pub rss_kb: Option<u64>,
    pub anon_huge_kb: Option<u64>,
}

#[cfg(target_os = "linux")]
pub fn snapshot() -> SmapsSnap {
    let text = match std::fs::read_to_string("/proc/self/smaps_rollup") {
        Ok(t) => t,
        Err(_) => return SmapsSnap::default(),
    };
    SmapsSnap {
        rss_kb: parse_kb(&text, "Rss:"),
        anon_huge_kb: parse_kb(&text, "AnonHugePages:"),
    }
}

#[cfg(not(target_os = "linux"))]
pub fn snapshot() -> SmapsSnap {
    SmapsSnap::default()
}

/// Strict field parse: line starting exactly with `field`, value a bare
/// u64 in kB. Missing/unparseable => `None` (NOT 0).
#[cfg(target_os = "linux")]
fn parse_kb(text: &str, field: &str) -> Option<u64> {
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix(field) {
            let val = rest.trim().strip_suffix("kB")?.trim();
            return val.parse::<u64>().ok();
        }
    }
    None
}
