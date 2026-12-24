//! Platform memory/CPU metrics helpers and the `WJ_SEGMODEL` counting
//! diagnostics for the G1 wild judge (extracted verbatim from
//! `enabled.rs`; no behavior change).

/// Linux: anonymous memory the kernel backs with transparent huge pages
/// (`AnonHugePages` of `/proc/self/smaps_rollup`), in bytes; 0 elsewhere.
pub(crate) fn anon_huge_bytes() -> u64 {
    std::fs::read_to_string("/proc/self/smaps_rollup")
        .ok()
        .and_then(|t| {
            t.lines()
                .find(|l| l.starts_with("AnonHugePages:"))
                .and_then(|l| l.split_whitespace().nth(1)?.parse::<u64>().ok())
        })
        .map_or(0, |kb| kb * 1024)
}

/// The largest unified sample seen so far (see [`observe_anon_huge_peak`]).
pub(crate) static ANON_HUGE_PEAK: std::sync::atomic::AtomicU64 =
    std::sync::atomic::AtomicU64::new(0);

/// Record one sampled `anon_huge_bytes` observation into the peak atomic
/// (Relaxed RMW; the value shares no payload with other atomics). Called by
/// the common sampler (`smaps::sample`) with the SAME observed value used for
/// snapshot selection, so `anon_huge_peak` and the smaps snapshot can never
/// disagree.
pub(crate) fn observe_anon_huge_peak(bytes: u64) {
    // `fetch_max(Relaxed)` counts observations in this measurement example
    // (monotonic max; Relaxed suffices — see module doc above).
    ANON_HUGE_PEAK.fetch_max(bytes, std::sync::atomic::Ordering::Relaxed);
}

#[path = "cpu_faults.rs"]
mod cpu_faults;
pub(crate) use cpu_faults::cpu_and_faults;

/// `WJ_SEGMODEL=1`: replays the small-block free stream through models of the own-thread free
/// lane (segment memo, then `own_cache`, then a hash probe that fills the cache) for several
/// cache shapes. Counts only; no timing. Blocks up to 1 KiB count as small; a segment is
/// 4 MiB aligned, its key is `address >> 22`.
pub(crate) struct SegVariant {
    name: &'static str,
    mask: usize,
    fold: bool,
    cache: Vec<usize>,
    memo: usize,
    memo_hits: u64,
    cache_hits: u64,
    hash_probes: u64,
}

impl SegVariant {
    fn new(name: &'static str, size: usize, fold: bool) -> Self {
        Self {
            name,
            mask: size - 1,
            fold,
            cache: vec![usize::MAX; size],
            memo: usize::MAX,
            memo_hits: 0,
            cache_hits: 0,
            hash_probes: 0,
        }
    }
    fn on_free(&mut self, k: usize) {
        if self.memo == k {
            self.memo_hits += 1;
            return;
        }
        let i = (if self.fold { k ^ (k >> 4) } else { k }) & self.mask;
        if self.cache[i] == k {
            self.cache_hits += 1;
            self.memo = k;
        } else {
            self.hash_probes += 1;
            self.cache[i] = k;
        }
    }
}

pub(crate) struct SegModel {
    variants: Vec<SegVariant>,
    keys: std::collections::BTreeSet<usize>,
    small: u64,
}

impl SegModel {
    pub(crate) fn new() -> Self {
        Self {
            variants: vec![
                SegVariant::new("16", 16, false),
                SegVariant::new("16fold", 16, true),
                SegVariant::new("32", 32, false),
                SegVariant::new("32fold", 32, true),
                SegVariant::new("64", 64, false),
                SegVariant::new("64fold", 64, true),
            ],
            keys: std::collections::BTreeSet::new(),
            small: 0,
        }
    }
    pub(crate) fn on_free(&mut self, p: *mut u8, size: usize) {
        if size > 1024 {
            return;
        }
        let k = (p as usize) >> 22;
        self.small += 1;
        self.keys.insert(k);
        for v in &mut self.variants {
            v.on_free(k);
        }
    }
    pub(crate) fn json(&self) -> String {
        let odd = self.keys.iter().filter(|k| *k & 1 == 1).count();
        let mut slots = [false; 16];
        for k in &self.keys {
            slots[k & 15] = true;
        }
        let v: Vec<String> = self
            .variants
            .iter()
            .map(|v| {
                format!(
                    "[\"{}\",{},{},{}]",
                    v.name, v.memo_hits, v.cache_hits, v.hash_probes
                )
            })
            .collect();
        format!(
            ",\"segmodel\":{{\"small\":{},\"distinct\":{},\"odd\":{},\"slots16\":{},\"v\":[{}]}}",
            self.small,
            self.keys.len(),
            odd,
            slots.iter().filter(|s| **s).count(),
            v.join(",")
        )
    }
}
