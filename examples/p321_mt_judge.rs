// p321_mt_judge entry point (task #323 implementation of the #321 standard
// benchmark coverage slot, first-phase modes `time` and `oracle` only).
// Feature-guarded for production absence exactly like
// `examples/g1_wild_judge.rs:44-56`; no `#[global_allocator]` is installed
// anywhere in this example.
#[cfg(feature = "production")]
#[path = "p321_mt_judge/enabled.rs"]
mod enabled;

// `p321_mt_judge/mod.rs` is the public module face; it contains only
// re-exports of `enabled`'s entry points.
#[cfg(feature = "production")]
#[path = "p321_mt_judge/mod.rs"]
mod api;

#[cfg(feature = "production")]
fn main() {
    api::run_main();
}

#[cfg(not(feature = "production"))]
fn main() {
    eprintln!("p321_mt_judge requires feature: production");
    std::process::exit(2);
}
