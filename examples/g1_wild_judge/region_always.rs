//! P654 arm `sefer_region_always`: the `sefer_default` static configuration
//! with `large-region` in mode `Always`; and the region record of it and of
//! `sefer_default`, which runs mode `Auto`.

use sefer_alloc::{
    CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode, SeferAlloc,
};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .large_region(LargeRegionConfig::new().mode(LargeRegionMode::Always));
pub(super) static REGION_ALWAYS: SeferAlloc = SeferAlloc::with_config(CONFIG);

/// The record suffix of `sefer_region_always`.
pub(super) fn record_json() -> String {
    record(&CONFIG, &REGION_ALWAYS)
}

/// The record suffix of `sefer_default`, built by `SeferAlloc::new(Keep)`.
pub(super) fn default_record_json(alloc: &SeferAlloc) -> String {
    record(&LargeCacheConfig::new(CachedPayloadDecommit::Keep), alloc)
}

/// `,"large_region":{…}`: requested, resolved and in force. `in_force` is
/// `null` without the diagnostic features or a bound heap.
fn record(config: &LargeCacheConfig, alloc: &SeferAlloc) -> String {
    format!(
        ",\"large_region\":{{\"requested\":\"{:?}\",\"resolved\":\"{:?}\",\"in_force\":{}}}",
        config.large_region,
        config.resolved_large_region(),
        in_force_json(alloc)
    )
}

fn in_force_json(alloc: &SeferAlloc) -> String {
    #[cfg(not(all(feature = "internals", feature = "bench-internals")))]
    let _ = alloc;
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    if let Some(s) = alloc.dbg_current_large_region() {
        return format!(
            "{{\"config\":\"{:?}\",\"regions\":{},\"regions_created\":{},\"regions_unmapped\":{},\"runs_carved\":{},\"runs_freed\":{},\"live_bytes\":{},\"idle_bytes\":{},\"share_bytes\":{},\"purged_bytes\":{},\"purge_refused\":{},\"map_refused\":{},\"share_refused\":{},\"advice_refused\":{},\"share_blocked\":{},\"gate_open\":{},\"gate_eligible\":{},\"gate_opened\":{},\"gate_closed\":{},\"gate_checks\":{}}}",
            s.in_force,
            s.regions,
            s.regions_created,
            s.regions_unmapped,
            s.runs_carved,
            s.runs_freed,
            s.live_bytes,
            s.idle_bytes,
            s.share_bytes,
            s.purged_bytes,
            s.purge_refused,
            s.map_refused,
            s.share_refused,
            s.advice_refused,
            s.share_blocked,
            s.gate.open,
            s.gate.eligible,
            s.gate.opened,
            s.gate.closed,
            s.gate.checks
        );
    }
    String::from("null")
}
