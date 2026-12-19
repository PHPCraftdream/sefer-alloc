//! `RESULT key=value` stdout lines for the judge record — moved verbatim from
//! `enabled.rs` (structure-limit split); identical cfg gates, byte-identical
//! output.

#[allow(clippy::too_many_arguments)]
#[cfg(all(
    feature = "internals",
    feature = "bench-internals",
    feature = "alloc-decommit"
))]
pub(super) fn print_result_lines(
    wall_ns: u128,
    pool_req: usize,
    pool_res: usize,
    reuse_delta: u64,
    p222_pool_res: usize,
    p222_adaptive_ceiling_req: usize,
    p222_adaptive_ceiling_resolved: usize,
    p222_pool_after_partial_shrink: usize,
    p222_post_shrink_rss_kib: u64,
    seg_reserved: u64,
    seg_released: u64,
    p222_seg_reserved_delta: u64,
    p222_seg_released_delta: u64,
    user_ms: u64,
    kernel_ms: u64,
    faults: u64,
) {
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT elapsed_ns={wall_ns}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT pool_req={pool_req}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT pool_res={pool_res}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_reuse_delta={reuse_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_pool_req=4");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_pool_res={p222_pool_res}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_adaptive_ceiling_req={p222_adaptive_ceiling_req}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_adaptive_ceiling_resolved={p222_adaptive_ceiling_resolved}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!(
        "RESULT p222_pool_after_partial_shrink={}",
        p222_pool_after_partial_shrink
    );
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!(
        "RESULT p222_post_shrink_rss_kib={}",
        p222_post_shrink_rss_kib
    );
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT seg_reserved={seg_reserved}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT seg_released={seg_released}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_seg_reserved_delta={p222_seg_reserved_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT p222_seg_released_delta={p222_seg_released_delta}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT user_ms={user_ms}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT kernel_ms={kernel_ms}");
    #[cfg(all(
        feature = "internals",
        feature = "bench-internals",
        feature = "alloc-decommit"
    ))]
    println!("RESULT faults={faults}");
}
