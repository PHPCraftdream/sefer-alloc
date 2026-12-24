//! P624 SeferAlloc arm driver for the installed-`#[global_allocator]` judge
//! (design `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md`
//! sections 1.1, 1.5, 2, 5).
//!
//! COPIED FROM `examples/p617_global_allocator_shared/sefer_judge.rs` (the
//! frozen P617 v2 shared judge; that file is NOT modified). The P624
//! differences are: `REPEAT_CHAINS = 1024` (P617 v2 had 512; design section
//! 2.5) and the P624 design path above. Everything else is unchanged from
//! P617 v2:
//! - v2 record schema `p617-global-allocator-record`, `schema_version: 2`
//!   (design section 5 O4 mandates the same schema v2 and same field set),
//!   with the `window` object and the exact fault/CPU split fields of design
//!   section 1.5 (`faults_minor`, `faults_major`, `faults_scope`, `user_ms`,
//!   `kernel_ms`, `user_kernel_source`, `tick_ms`, `thread_cpu_ns`,
//!   `process_cpu_ns`, `cpu_clock_source`);
//! - the `sefer` / `sefer_control` arm argument pair on the same plain-default
//!   static (record `arm` = the argument, `binary` fixed);
//! - the repeated window scenario `realloc_x2_warm_repeat` (R = 1024 chains of
//!   the frozen `workload::run_timed(Scenario::ReallocX2Warm, seed, scale)`
//!   inside ONE outer `Instant` timer, ops summed and checksum folded, one
//!   untimed warm-up before);
//! - a `proc_stats` bracket read strictly outside the timed region: one
//!   discarded warm read after `workload::warmup`, the baseline read before
//!   the timer, and the post read AFTER the realloc-counter read: the
//!   counter window must contain only the workload, and `parse_stat`'s
//!   `Vec<&str>` growth once contaminated it by exactly +4
//!   `realloc_calls` (run 50677777549, oracle O3 fail-closed);
//! - `window.cache_budget_bytes` stamped from
//!   `LargeCacheConfig::resolved_budget_bytes()`;
//! - O2 activation oracle in the judge: both knob arms (`sefer_rmmin1`,
//!   `sefer_hpbmin1`) require exactly `repeat_chains` positive fresh-advice
//!   attempts (1 in Job W, 1024 in Job R); plain `sefer`/`sefer_control` are
//!   recorded, not gated.
//!
//! The workload is the frozen `examples/p454_global_allocator_shared/workload.rs`
//! reused unchanged via `#[path]`, never copied. All workload allocations go
//! through `std::alloc` in that module (the installed global allocator entry
//! point), not through a named `SeferAlloc` handle.

#![allow(clippy::cast_precision_loss)]

use std::time::Instant;

use sefer_alloc::alloc_core::policy::large_thp_runtime::{ThpRuntime, ThpTuple};
use sefer_alloc::registry::config_conflicts_total;
use sefer_alloc::{
    LargeCacheConfig, LargeThpGradient, LargeThpMode, SeferAlloc, ThpExtent, ThpOrigins,
};

use super::proc_stats::{self, Snapshot};
use super::workload::{self, Scenario};

const MIB: usize = 1024 * 1024;
const REALLOC_MIN: usize = MIB;
const DEFAULT_MIN: usize = 8 * MIB;
const REPEAT_CHAINS: u64 = 1024;
const SINGLE_OPS: u64 = 18;
const TICK_MS: u64 = 10;

const SCENARIO_SINGLE: &str = "realloc_x2_warm";
const SCENARIO_REPEAT: &str = "realloc_x2_warm_repeat";

const FAULTS_SCOPE: &str = "proc_self_stat_fields_10_12_delta_bracketing_timer";
const USER_KERNEL_SOURCE: &str = "proc_self_stat_utime_stime_ticks_user_hz_100";
const CPU_CLOCK_SOURCE: &str = "clock_gettime_CLOCK_THREAD_PROCESS_CPUTIME_ID_via_extern_c";

fn die(msg: &str) -> ! {
    eprintln!("p624 global allocator judge: error: {msg}");
    std::process::exit(2);
}

/// Independently expected (requested) THP tuple literal, NOT derived from
/// `LargeCacheConfig::resolved_thp_tuple()`.
pub fn requested_tuple(min_bytes: usize, realloc_min: Option<usize>) -> ThpTuple {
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
        thp.min_bytes = min_bytes;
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

fn opt_json(value: Option<u64>) -> String {
    match value {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    }
}

fn opt_usize_json(value: Option<usize>) -> String {
    match value {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    }
}

fn checked_delta(name: &str, pre: u64, post: u64) -> u64 {
    post.checked_sub(pre).unwrap_or_else(|| {
        die(&format!(
            "{name} counter decreased during the run ({pre} -> {post})"
        ))
    })
}

fn cpu_delta(pre: Option<u64>, post: Option<u64>) -> Option<u64> {
    match (pre, post) {
        (Some(a), Some(b)) if b >= a => Some(b - a),
        _ => None,
    }
}

fn parse_args(allowed_arms: &[&'static str]) -> (&'static str, &'static str, u64, f64, bool) {
    let args: Vec<String> = std::env::args().collect();
    if !(4..=5).contains(&args.len()) {
        die("usage: <scenario> <arm> <seed> [scale]");
    }
    let (scenario, repeat) = match args[1].as_str() {
        SCENARIO_SINGLE => (SCENARIO_SINGLE, false),
        SCENARIO_REPEAT => (SCENARIO_REPEAT, true),
        _ => die("unknown scenario (expected realloc_x2_warm|realloc_x2_warm_repeat)"),
    };
    let arm = allowed_arms
        .iter()
        .copied()
        .find(|candidate| *candidate == args[2])
        .unwrap_or_else(|| {
            die(&format!(
                "arm argument {:?} is not accepted by this binary",
                args[2]
            ))
        });
    let seed: u64 = args[3]
        .parse()
        .unwrap_or_else(|_| die("seed must be an unsigned integer"));
    let scale: f64 = args.get(4).map_or(1.0, |s| {
        s.parse().unwrap_or_else(|_| die("scale must be a number"))
    });
    if !(scale > 0.0 && scale <= 2.0) {
        die("scale outside (0, 2]");
    }
    (scenario, arm, seed, scale, repeat)
}

fn expected_requested_checks(arm: &str, requested: ThpTuple) {
    match arm {
        "sefer" | "sefer_control" => {
            if requested.huge_page_realloc_min_bytes.is_some() {
                die("plain sefer requested tuple must leave huge_page_realloc_min_bytes unset");
            }
            if requested.min_bytes != DEFAULT_MIN {
                die("plain sefer requested tuple must keep the 8 MiB global minimum");
            }
        }
        "sefer_rmmin1" => {
            if requested.huge_page_realloc_min_bytes != Some(REALLOC_MIN) {
                die("sefer_rmmin1 requested tuple must set huge_page_realloc_min_bytes(1 MiB)");
            }
            if requested.min_bytes != DEFAULT_MIN {
                die("sefer_rmmin1 requested tuple must keep the 8 MiB global minimum");
            }
        }
        "sefer_hpbmin1" => {
            if requested.huge_page_realloc_min_bytes.is_some() {
                die("sefer_hpbmin1 requested tuple must leave huge_page_realloc_min_bytes unset");
            }
            if requested.min_bytes != REALLOC_MIN {
                die("sefer_hpbmin1 requested tuple must set the 1 MiB global minimum");
            }
        }
        _ => die("Sefer driver called with an unknown arm"),
    }
}

/// Sum of every `AnonHugePages: <n> kB` line in `/proc/self/smaps_rollup`,
/// KiB. Std-only; `None` on non-Linux, read error or any parse/overflow
/// failure -- JSON `null`, never a fabricated zero.
fn anon_huge_pages_kib() -> Option<u64> {
    if cfg!(not(target_os = "linux")) {
        return None;
    }
    let text = std::fs::read_to_string("/proc/self/smaps_rollup").ok()?;
    let mut total = 0u64;
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("AnonHugePages:") {
            let trimmed = rest.trim();
            let without_unit = trimmed.strip_suffix("kB")?;
            let kib: u64 = match without_unit.trim().parse() {
                Ok(v) => v,
                Err(_) => return None,
            };
            total = total.checked_add(kib)?;
        }
    }
    Some(total)
}

fn run_repeated(seed: u64, scale: f64) -> (u64, u64, u64) {
    let t0 = Instant::now();
    let mut ops = 0u64;
    let mut checksum = seed;
    for _ in 0..REPEAT_CHAINS {
        let timed = workload::run_timed(Scenario::ReallocX2Warm, seed, scale);
        ops += timed.ops;
        checksum = checksum.rotate_left(5) ^ timed.checksum;
    }
    let wall_ns = t0.elapsed().as_nanos() as u64;
    (ops, wall_ns, checksum)
}

type SplitFields = (
    Option<u64>,
    Option<u64>,
    Option<u64>,
    Option<u64>,
    Option<u64>,
    Option<u64>,
);

fn split_stats(pre: Option<Snapshot>, post: Option<Snapshot>) -> SplitFields {
    match (pre, post) {
        (Some(pre), Some(post)) => {
            let faults_minor = checked_delta("faults_minor", pre.faults_minor, post.faults_minor);
            let faults_major = checked_delta("faults_major", pre.faults_major, post.faults_major);
            let utime_ticks = checked_delta("utime_ticks", pre.utime_ticks, post.utime_ticks);
            let stime_ticks = checked_delta("stime_ticks", pre.stime_ticks, post.stime_ticks);
            let user_ms = utime_ticks
                .checked_mul(TICK_MS)
                .unwrap_or_else(|| die("user_ms overflow"));
            let kernel_ms = stime_ticks
                .checked_mul(TICK_MS)
                .unwrap_or_else(|| die("kernel_ms overflow"));
            (
                Some(faults_minor),
                Some(faults_major),
                Some(user_ms),
                Some(kernel_ms),
                cpu_delta(pre.thread_cpu_ns, post.thread_cpu_ns),
                cpu_delta(pre.process_cpu_ns, post.process_cpu_ns),
            )
        }
        (None, None) => (None, None, None, None, None, None),
        _ => die("proc_stats availability changed between bracket reads"),
    }
}

pub fn run_main(
    binary: &'static str,
    allowed_arms: &[&'static str],
    config: LargeCacheConfig,
    requested: ThpTuple,
) {
    let config_conflicts_pre = config_conflicts_total();
    let tuple_conflicts_pre = ThpRuntime::conflicts();
    let (scenario_name, arm, seed, scale, repeat) = parse_args(allowed_arms);
    expected_requested_checks(arm, requested);
    let repeat_chains: u64 = if repeat { REPEAT_CHAINS } else { 1 };
    let expected_ops = SINGLE_OPS * repeat_chains;

    // Warm-up and a discarded proc_stats warm read strictly outside the
    // timed region and outside both counter/advice windows.
    workload::warmup(Scenario::ReallocX2Warm);
    if let Err(err) = proc_stats::sample() {
        die(&err);
    }

    let stats_pre = proc_stats::sample().unwrap_or_else(|err| die(&err));
    let counters_pre = SeferAlloc::dbg_realloc_counters();
    let advice_pre = ThpRuntime::dbg_fresh_advice_telemetry();

    let (ops, wall_ns, checksum) = if repeat {
        run_repeated(seed, scale)
    } else {
        let timed = workload::run_timed(Scenario::ReallocX2Warm, seed, scale);
        (timed.ops, timed.wall_ns, timed.checksum)
    };

    // Counter window FIRST (it must contain only the workload), then the
    // post proc_stats snapshot: `parse_stat`'s `Vec<&str>` growth adds 4
    // realloc-move legs (960 bytes) if read inside the window (run
    // 50677777549, O3 fail-closed). Then advice/memory reads.
    let counters_post = SeferAlloc::dbg_realloc_counters();
    let stats_post = proc_stats::sample().unwrap_or_else(|err| die(&err));
    let advice_post = ThpRuntime::dbg_fresh_advice_telemetry();
    let mem = proc_memstat::snapshot();

    if ops != expected_ops {
        die(&format!(
            "measured ops {ops} != expected {expected_ops} for {scenario_name}"
        ));
    }
    if wall_ns == 0 {
        die("measured workload produced zero wall time");
    }

    let mut counters = [0u64; 8];
    for (i, slot) in counters.iter_mut().enumerate() {
        *slot = checked_delta("realloc", counters_pre[i], counters_post[i]);
    }
    let advice_attempts = checked_delta(
        "realloc_move fresh-advice attempts",
        advice_pre[1][0],
        advice_post[1][0],
    );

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

    let knob_arm = arm == "sefer_rmmin1" || arm == "sefer_hpbmin1";
    let advice_applicable = knob_arm;
    if knob_arm && advice_attempts != repeat_chains {
        die(&format!(
            "O2 activation oracle failed for {arm} on {scenario_name}: expected \
             {repeat_chains} fresh-advice attempts, got {advice_attempts}"
        ));
    }

    let (faults_minor, faults_major, user_ms, kernel_ms, thread_cpu_ns, process_cpu_ns) =
        split_stats(stats_pre, stats_post);

    let anon_huge_pages_kib = anon_huge_pages_kib();
    let peak_rss = match mem.peak_rss {
        Some(v) if v > 0 => v,
        _ => die("peak RSS unavailable"),
    };
    let ns_per_op = wall_ns as f64 / ops as f64;
    let knobs = match requested.huge_page_realloc_min_bytes {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    };
    let knob_name = if arm == "sefer_hpbmin1" {
        "huge_page_block_min_bytes"
    } else {
        "huge_page_realloc_min_bytes"
    };
    let config_json = format!(
        concat!(
            r#"{{"applicable":true,"knob":"{}","#,
            r#""requested_realloc_min_bytes":{},"requested_min_bytes":{},"#,
            r#""configured_at":"global_allocator_static_init_before_first_allocation","#,
            r#""requested":{},"resolved":{},"process":{},"#,
            r#""config_conflicts_delta":{},"tuple_conflicts_delta":{},"#,
            r#""requested_source":"independent_expected_tuple_literal","#,
            r#""resolved_source":"LargeCacheConfig::dbg_resolved_thp_tuple","#,
            r#""process_source":"ThpRuntime::current"}}"#
        ),
        knob_name,
        knobs,
        requested.min_bytes,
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
    let window_mode = if repeat {
        "repeated_chain"
    } else {
        "single_chain"
    };
    let window_json = format!(
        r#"{{"mode":"{}","repeat_chains":{},"ops":{},"cache_budget_bytes":{}}}"#,
        window_mode,
        repeat_chains,
        ops,
        opt_usize_json(config.resolved_budget_bytes()),
    );
    let pid = std::process::id();
    let os = std::env::consts::OS;
    let anon_json = match anon_huge_pages_kib {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    };
    let record = format!(
        concat!(
            r#"{{"schema":"p617-global-allocator-record","schema_version":2,"#,
            r#""entrypoint":"installed_global_allocator","#,
            r#""scenario":"{}","arm":"{}","binary":"{}","global_allocator":"SeferAlloc","#,
            r#""seed":{},"scale":{},"ops":{},"wall_ns":{},"ns_per_op":{:.4},"#,
            r#""peak_rss":{},"end_rss":{},"anon_huge_pages_kib":{},"checksum":{},"#,
            r#""window":{},"#,
            r#""faults_minor":{},"faults_major":{},"faults_scope":"{}","#,
            r#""user_ms":{},"kernel_ms":{},"user_kernel_source":"{}","#,
            r#""tick_ms":{},"thread_cpu_ns":{},"process_cpu_ns":{},"#,
            r#""cpu_clock_source":"{}","#,
            r#""process":{{"pid":{},"os":"{}","isolation":"one_arm_per_process","#,
            r#""binary":"{}","global_allocator":"SeferAlloc"}},"#,
            r#""config":{},"#,
            r#""path_oracle":{{"observer_name":"fresh_advice_realloc_move_attempts","#,
            r#""observer_present":true,"observer_count":{},"advice_applicable":{}}},"#,
            r#""realloc_counters":{},"#,
            r#""realloc_advice_attempts":{},"realloc_advice_applicable":{}}}"#
        ),
        scenario_name,
        arm,
        binary,
        seed,
        scale,
        ops,
        wall_ns,
        ns_per_op,
        peak_rss,
        mem.rss,
        anon_json,
        checksum,
        window_json,
        opt_json(faults_minor),
        opt_json(faults_major),
        FAULTS_SCOPE,
        opt_json(user_ms),
        opt_json(kernel_ms),
        USER_KERNEL_SOURCE,
        TICK_MS,
        opt_json(thread_cpu_ns),
        opt_json(process_cpu_ns),
        CPU_CLOCK_SOURCE,
        pid,
        os,
        binary,
        config_json,
        advice_attempts,
        advice_applicable,
        counters_json,
        advice_attempts,
        advice_applicable,
    );
    println!("{record}");
}
