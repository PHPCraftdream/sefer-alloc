//! Task #314 stage 1 — `/proc/self/smaps_rollup` phase snapshots for the
//! p313 fault probe. Linux-only real reads; off-Linux / unreadable file /
//! missing or invalid fields all degrade to `None` (JSON null), never a
//! fake 0. Called strictly at phase boundaries, never inside the timed
//! region.

/// One boundary snapshot: strict kB parses of `Rss:` and `AnonHugePages:`.
/// `None` = unavailable (missing line, invalid number, or no smaps_rollup).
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

/// Strict field parse: a line starting exactly with `field` whose value is a
/// bare u64 in kB. A missing line yields `None` (NOT 0); an unparseable or
/// negative value also yields `None`.
#[cfg(target_os = "linux")]
fn parse_kb(text: &str, field: &str) -> Option<u64> {
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix(field) {
            let rest = rest.trim();
            let val = rest.strip_suffix("kB")?.trim();
            return val.parse::<u64>().ok();
        }
    }
    None
}

/// Per-phase smaps deltas: saturating end - start, present only when BOTH
/// boundary values exist; `end` is the absolute post-phase AnonHugePages.
#[derive(Clone, Copy)]
pub struct SmapsPhase {
    pub rss_kb_delta: Option<u64>,
    pub anon_huge_kb_delta: Option<u64>,
    pub anon_huge_kb_end: Option<u64>,
}

impl SmapsPhase {
    pub fn delta(before: SmapsSnap, after: SmapsSnap) -> Self {
        Self {
            rss_kb_delta: match (before.rss_kb, after.rss_kb) {
                (Some(a), Some(b)) => Some(b.saturating_sub(a)),
                _ => None,
            },
            anon_huge_kb_delta: match (before.anon_huge_kb, after.anon_huge_kb) {
                (Some(a), Some(b)) => Some(b.saturating_sub(a)),
                _ => None,
            },
            anon_huge_kb_end: after.anon_huge_kb,
        }
    }
}
