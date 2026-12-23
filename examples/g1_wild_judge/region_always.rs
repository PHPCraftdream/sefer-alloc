//! P654 arm `sefer_region_always`: the `sefer_default` static configuration
//! with `large-region` in mode `Always`.

use sefer_alloc::{
    CachedPayloadDecommit, LargeCacheConfig, LargeRegionConfig, LargeRegionMode, SeferAlloc,
};

const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .large_region(LargeRegionConfig::new().mode(LargeRegionMode::Always));
pub(super) static REGION_ALWAYS: SeferAlloc = SeferAlloc::with_config(CONFIG);

/// The `,"large_region":{…}` record suffix: requested, resolved and in force.
/// `in_force` is `null` without the diagnostic features or a bound heap.
pub(super) fn record_json() -> String {
    format!(
        ",\"large_region\":{{\"requested\":\"{:?}\",\"resolved\":\"{:?}\",\"in_force\":{}}}",
        CONFIG.large_region,
        CONFIG.resolved_large_region(),
        in_force_json()
    )
}

fn in_force_json() -> String {
    #[cfg(all(feature = "internals", feature = "bench-internals"))]
    if let Some(s) = REGION_ALWAYS.dbg_current_large_region() {
        return format!(
            "{{\"config\":\"{:?}\",\"regions\":{},\"regions_created\":{},\"regions_unmapped\":{},\"runs_carved\":{},\"runs_freed\":{},\"live_bytes\":{},\"idle_bytes\":{},\"share_bytes\":{},\"purged_bytes\":{},\"purge_refused\":{},\"map_refused\":{},\"share_refused\":{},\"advice_refused\":{}}}",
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
            s.advice_refused
        );
    }
    String::from("null")
}
