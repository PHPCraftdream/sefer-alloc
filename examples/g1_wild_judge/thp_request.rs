/// Task #395: clean transfer of the `sefer_pool` THP-request readback selection
/// and JSON serialization from `enabled.rs`; the emitted bytes for the
/// applicable case are identical to the legacy output.
///
/// `thp_req_applies` means "the huge-page threshold is really applicable in
/// this build": true only for `Arm::SeferPool` AND without the `numa-aware`
/// feature (under `numa-aware` the THP runtime is unavailable, so the
/// `sefer_pool` arm also reports `thp_req_applies: false` with `null`
/// request/response). The readback of an applicable request in a build
/// without bench-internals remains a separate state: `applies: true` with a
/// numeric `thp_req` and a `null` `thp_res`.
pub(crate) fn thp_request_json(
    os: String,
    arm: super::Arm,
    pool_req: usize,
    pool_res: usize,
    thp_req: usize,
) -> String {
    let applies = matches!(arm, super::Arm::SeferPool) && !cfg!(feature = "numa-aware");
    #[cfg(all(feature = "bench-internals", not(feature = "numa-aware")))]
    let (thp_res, thp_hinted) = if applies {
        (
            Some(sefer_alloc::alloc_core::AllocCore::dbg_huge_page_after_segments()),
            sefer_alloc::alloc_core::AllocCore::dbg_thp_hinted_small_segments(),
        )
    } else {
        (None, 0)
    };
    #[cfg(not(all(feature = "bench-internals", not(feature = "numa-aware"))))]
    let (thp_res, thp_hinted): (Option<u64>, u64) = (None, 0);
    match (applies, thp_res) {
        (true, Some(v)) => format!(
            "{os},\"pool_req\":{pool_req},\"pool_res\":{pool_res},\"thp_req\":{thp_req},\"thp_res\":{v},\"thp_hinted\":{thp_hinted},\"thp_req_applies\":true"
        ),
        (true, None) => format!(
            "{os},\"pool_req\":{pool_req},\"pool_res\":{pool_res},\"thp_req\":{thp_req},\"thp_res\":null,\"thp_hinted\":{thp_hinted},\"thp_req_applies\":true"
        ),
        (false, _) => format!(
            "{os},\"pool_req\":{pool_req},\"pool_res\":{pool_res},\"thp_req\":null,\"thp_res\":null,\"thp_hinted\":{thp_hinted},\"thp_req_applies\":false"
        ),
    }
}
