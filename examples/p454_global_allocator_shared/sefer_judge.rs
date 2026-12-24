//! P454 SeferAlloc arm driver for the installed-`#[global_allocator]` judge.
//!
//! Compiled only under `alloc-global + alloc-decommit + internals +
//! bench-internals` and `not(numa-aware)` — the availability conjunction of
//! `LargeCacheConfig::dbg_resolved_thp_tuple`, the `large_thp_runtime`
//! process tuple, and the fresh-advice/realloc observers. Under any other
//! feature row the example root compiles a fail-closed fallback `main`
//! (exit 2 before any workload or JSON).
//!
//! The `#[global_allocator]` static lives in the example root, initialized
//! with `SeferAlloc::with_config(CONFIG)`: the P410 knob
//! `LargeCacheConfig::huge_page_realloc_min_bytes(1 << 20)` (rmmin1 arm) or
//! the unset default (sefer arm) is therefore fixed before the process's
//! first allocator allocation. All workload allocations go through
//! `std::alloc::{alloc, realloc, dealloc}` in the shared workload module —
//! the installed global allocator entry point — not through a named
//! `SeferAlloc` handle.
//!
//! Evidence in each one-line JSON record (strict; a violation exits 2 before
//! any JSON is printed):
//! - R26-4 config evidence: independently constructed `requested` tuple,
//!   `resolved` from `LargeCacheConfig::dbg_resolved_thp_tuple()`, `process`
//!   from `ThpRuntime::current()`, and zero `config_conflicts_delta` /
//!   `tuple_conflicts_delta` (checked subtraction from pre-workload reads).
//! - R30-8 path telemetry: BOTH Sefer arms are built with `bench-internals`,
//!   so both carry `observer_name = "fresh_advice_realloc_move_attempts"`,
//!   `observer_present = true`, and a numeric `observer_count` delta over the
//!   same timed window (`ThpRuntime::dbg_fresh_advice_telemetry()[1][0]`).
//!   `sefer_rmmin1` has the hard oracle: `> 0` on the x2 cold/warm chains and
//!   exactly `0` on x1p25, whose geometry stays below 1 MiB. Plain `sefer`
//!   reports its numeric delta without any asserted value (no independently
//!   justified plain-sefer count oracle exists in the requirements). `mi` is
//!   emitted by its own binary with a null observer (`observer_present =
//!   false`, `observer_count = null`), never a fabricated zero.
//! - Realloc counters: process-wide `SeferAlloc::dbg_realloc_counters()`
//!   deltas over `[timer start, timer stop)` for every Sefer arm; `mi` reports
//!   every counter as `null`.

#![allow(clippy::cast_precision_loss)]

use sefer_alloc::alloc_core::policy::large_thp_runtime::{ThpRuntime, ThpTuple};
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{
    LargeCacheConfig, LargeThpGradient, LargeThpMode, SeferAlloc, ThpExtent, ThpOrigins,
};

use super::workload::{self, Scenario};

const MIB: usize = 1024 * 1024;
const REALLOC_MIN: usize = MIB;

fn die(msg: &str) -> ! {
    eprintln!("p454 global allocator judge: error: {msg}");
    std::process::exit(2);
}

/// Independently expected (requested) THP tuple literal, NOT derived from
/// `LargeCacheConfig::resolved_thp_tuple()`: every default field is written
/// out explicitly; the only arm-specific field is the rmmin1 knob value.
pub fn requested_tuple(realloc_min: Option<usize>) -> ThpTuple {
    let mode = if cfg!(all(
        target_os = "linux",
        feature = "alloc-decommit",
        not(feature = "numa-aware")
    )) {
        LargeThpMode::Always
    } else {
        LargeThpMode::Off
    };
    {
        let mut thp = ThpTuple::DEFAULT;
        thp.mode = mode;
        thp.min_bytes = 8 * MIB;
        thp.budget_bytes = 0;
        thp.gradient = LargeThpGradient::CAUTIOUS;
        thp.extent = ThpExtent::PayloadPrefix;
        thp.origins = ThpOrigins::Both;
        thp.huge_page_realloc_min_bytes = realloc_min;
        thp
    }
}

fn gradient_name(gradient: LargeThpGradient) -> &'static str {
    if gradient == LargeThpGradient::CAUTIOUS {
        "CAUTIOUS"
    } else if gradient == LargeThpGradient::EAGER {
        "EAGER"
    } else if gradient == LargeThpGradient::STEADY {
        "STEADY"
    } else {
        "custom"
    }
}

fn tuple_json(tuple: ThpTuple) -> String {
    let realloc_min = match tuple.huge_page_realloc_min_bytes {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    };
    format!(
        r#"{{"mode":"{:?}","min_bytes":{},"budget_bytes":{},"gradient":"{}","extent":"{:?}","origins":"{:?}","huge_page_realloc_min_bytes":{}}}"#,
        tuple.mode,
        tuple.min_bytes,
        tuple.budget_bytes,
        gradient_name(tuple.gradient),
        tuple.extent,
        tuple.origins,
        realloc_min,
    )
}

fn checked_delta(name: &str, pre: u64, post: u64) -> u64 {
    post.checked_sub(pre).unwrap_or_else(|| {
        die(&format!(
            "{name} counter decreased during the run ({pre} -> {post})"
        ))
    })
}

fn parse_args(expected_arm: &'static str) -> (Scenario, u64, f64) {
    let args: Vec<String> = std::env::args().collect();
    if !(4..=5).contains(&args.len()) {
        die("usage: <scenario> <arm> <seed> [scale]");
    }
    let scenario = workload::parse_scenario(&args[1]).unwrap_or_else(|| {
        die("unknown scenario (expected realloc_x2_cold|realloc_x2_warm|realloc_x1p25|phase)")
    });
    if args[2] != expected_arm {
        die(&format!(
            "arm argument {:?} does not match this binary's compile-time arm {expected_arm:?}",
            args[2]
        ));
    }
    let seed: u64 = args[3]
        .parse()
        .unwrap_or_else(|_| die("seed must be an unsigned integer"));
    let scale: f64 = args.get(4).map_or(1.0, |s| {
        s.parse().unwrap_or_else(|_| die("scale must be a number"))
    });
    if !(scale > 0.0 && scale <= 2.0) {
        die("scale outside (0, 2]");
    }
    (scenario, seed, scale)
}

pub fn run_main(
    expected_arm: &'static str,
    binary: &'static str,
    config: LargeCacheConfig,
    requested: ThpTuple,
) {
    // The config static is fixed before ALL allocator allocations (including
    // std/process startup and CLI-argument allocation through the configured
    // static). Conflict baselines are read here, before this function's own
    // CLI parsing / workload allocations; passive atomics only.
    let config_conflicts_pre = config_conflicts_total();
    let tuple_conflicts_pre = ThpRuntime::conflicts();
    let (scenario, seed, scale) = parse_args(expected_arm);
    if expected_arm == "sefer_rmmin1" {
        if requested.huge_page_realloc_min_bytes != Some(REALLOC_MIN) {
            die("sefer_rmmin1 requested tuple must set huge_page_realloc_min_bytes(1 MiB)");
        }
    } else if expected_arm == "sefer" {
        if requested.huge_page_realloc_min_bytes.is_some() {
            die("plain sefer requested tuple must leave huge_page_realloc_min_bytes unset");
        }
    } else {
        die("Sefer driver called with an unknown arm");
    }

    // Warm-up (realloc_x2_warm only) is strictly outside the timed region and
    // outside both counter/advice windows below.
    workload::warmup(scenario);

    let counters_pre = SeferAlloc::dbg_realloc_counters();
    let advice_pre = ThpRuntime::dbg_fresh_advice_telemetry();
    let timed = workload::run_timed(scenario, seed, scale);
    let counters_post = SeferAlloc::dbg_realloc_counters();
    let advice_post = ThpRuntime::dbg_fresh_advice_telemetry();
    let mem = proc_memstat::snapshot();

    let mut counters = [0u64; 8];
    for (i, slot) in counters.iter_mut().enumerate() {
        *slot = checked_delta("realloc", counters_pre[i], counters_post[i]);
    }

    let resolved = config.dbg_resolved_thp_tuple();
    let process = ThpRuntime::current();
    let config_conflicts_delta = checked_delta(
        "config_conflicts",
        config_conflicts_pre,
        config_conflicts_total(),
    );
    let tuple_conflicts_delta = checked_delta(
        "thp_tuple_conflicts",
        tuple_conflicts_pre,
        ThpRuntime::conflicts(),
    );
    if requested != resolved {
        die("requested tuple disagrees with LargeCacheConfig::dbg_resolved_thp_tuple()");
    }
    if process != resolved {
        die("ThpRuntime::current() disagrees with the resolved tuple");
    }
    if config_conflicts_delta != 0 || tuple_conflicts_delta != 0 {
        die("nonzero config conflict delta");
    }

    // Both Sefer binaries require bench-internals: the fresh-advice observer
    // is compiled and read for BOTH arms over the same timed window. Only the
    // rmmin1 arm has a value oracle; plain sefer is numeric and unconstrained.
    let advice_attempts = checked_delta(
        "realloc_move fresh-advice attempts",
        advice_pre[1][0],
        advice_post[1][0],
    );
    let advice_applicable = expected_arm == "sefer_rmmin1"
        && matches!(scenario, Scenario::ReallocX2Cold | Scenario::ReallocX2Warm);
    if expected_arm == "sefer_rmmin1" {
        match scenario {
            Scenario::ReallocX2Cold | Scenario::ReallocX2Warm => {
                if advice_attempts == 0 {
                    die("sefer_rmmin1 x2 path oracle failed: 0 realloc_move advice attempts");
                }
            }
            Scenario::ReallocX1p25 => {
                if advice_attempts != 0 {
                    die("sefer_rmmin1 x1p25 path oracle failed: expected 0 realloc_move advice attempts");
                }
            }
            Scenario::Phase => {}
        }
    }

    let peak_rss = match mem.peak_rss {
        Some(v) if v > 0 => v,
        _ => die("peak RSS unavailable"),
    };
    let ops = timed.ops;
    if ops == 0 || timed.wall_ns == 0 {
        die("measured workload produced zero ops or zero wall time");
    }
    let ns_per_op = timed.wall_ns as f64 / ops as f64;
    let knobs = match requested.huge_page_realloc_min_bytes {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    };
    let observer_count_json = advice_attempts.to_string();
    let observer_name_json = r#""fresh_advice_realloc_move_attempts""#;
    let config_json = format!(
        concat!(
            r#"{{"applicable":true,"knob":"huge_page_realloc_min_bytes","#,
            r#""requested_realloc_min_bytes":{},"#,
            r#""configured_at":"global_allocator_static_init_before_first_allocation","#,
            r#""requested":{},"resolved":{},"process":{},"#,
            r#""config_conflicts_delta":{},"tuple_conflicts_delta":{},"#,
            r#""requested_source":"independent_expected_tuple_literal","#,
            r#""resolved_source":"LargeCacheConfig::dbg_resolved_thp_tuple","#,
            r#""process_source":"ThpRuntime::current"}}"#
        ),
        knobs,
        tuple_json(requested),
        tuple_json(resolved),
        tuple_json(process),
        config_conflicts_delta,
        tuple_conflicts_delta,
    );
    let counters_json = format!(
        concat!(
            r#"{{"realloc_calls":{},"realloc_inplace":{},"realloc_move_dest_small":{},"#,
            r#""realloc_move_dest_large_realloc_move":{},"realloc_move_dest_large_alloc":{},"#,
            r#""realloc_move_bytes":{},"realloc_move_origin_realloc_move":{},"#,
            r#""realloc_move_origin_alloc":{},"#,
            r#""scope":"process_wide_delta_window_timer_start_to_stop","#,
            r#""instrumentation":"bench_internals_on_times_include_overhead"}}"#
        ),
        counters[0],
        counters[1],
        counters[2],
        counters[3],
        counters[4],
        counters[5],
        counters[6],
        counters[7],
    );
    let pid = std::process::id();
    let os = std::env::consts::OS;
    let scenario_name = scenario.name();
    let record = format!(
        concat!(
            r#"{{"schema":"p454-global-allocator-record","schema_version":1,"#,
            r#""entrypoint":"installed_global_allocator","#,
            r#""scenario":"{}","arm":"{}","binary":"{}","global_allocator":"SeferAlloc","#,
            r#""seed":{},"scale":{},"ops":{},"wall_ns":{},"ns_per_op":{:.4},"#,
            r#""peak_rss":{},"end_rss":{},"checksum":{},"#,
            r#""process":{{"pid":{},"os":"{}","isolation":"one_arm_per_process","#,
            r#""binary":"{}","global_allocator":"SeferAlloc"}},"#,
            r#""config":{},"#,
            r#""path_oracle":{{"observer_name":{},"observer_present":{},"#,
            r#""observer_count":{},"advice_applicable":{}}},"#,
            r#""realloc_counters":{},"#,
            r#""realloc_advice_attempts":{},"realloc_advice_applicable":{}}}"#
        ),
        scenario_name,
        expected_arm,
        binary,
        seed,
        scale,
        ops,
        timed.wall_ns,
        ns_per_op,
        peak_rss,
        mem.rss,
        timed.checksum,
        pid,
        os,
        binary,
        config_json,
        observer_name_json,
        true,
        observer_count_json,
        advice_applicable,
        counters_json,
        observer_count_json,
        advice_applicable,
    );
    println!("{record}");
}
