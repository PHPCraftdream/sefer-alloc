//! P624 mimalloc arm driver for the installed-`#[global_allocator]` judge
//! (design `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md`
//! sections 1.5, 2.1, 5).
//!
//! COPIED FROM `examples/p617_global_allocator_shared/mimalloc_judge.rs` (the
//! frozen P617 v2 mi driver; that file is NOT modified). The only P624
//! difference is `REPEAT_CHAINS = 1024` (P617 v2 had 512; design section
//! 2.5). Unchanged from P617 v2: the v2 record fields with the
//! `p617-global-allocator-record` v2 schema (design section 5 O4 mandates the
//! same schema v2 and same field set), the `window` object
//! (`cache_budget_bytes: null` -- mi has no budget knob), the `proc_stats`
//! fault/CPU bracket reads strictly outside the timed region (one discarded
//! warm read before the baseline), the repeated-window scenario
//! `realloc_x2_warm_repeat` (R = 1024 frozen chains inside one outer timer),
//! and the post-timed-region `anon_huge_pages_kib` reader.
//!
//! mimalloc is installed as the process's `#[global_allocator]` in this
//! separate binary; all workload allocations go through `std::alloc` in the
//! frozen shared workload module. There are no Sefer observers here: config,
//! counters and path-observer fields are JSON null (never fabricated zeros).

#![allow(clippy::cast_precision_loss)]

use std::time::Instant;

use super::proc_stats::{self, Snapshot};
use super::workload::{self, Scenario};

const REPEAT_CHAINS: u64 = 1024;
const SINGLE_OPS: u64 = 18;
const TICK_MS: u64 = 10;

const SCENARIO_SINGLE: &str = "realloc_x2_warm";
const SCENARIO_REPEAT: &str = "realloc_x2_warm_repeat";

const FAULTS_SCOPE: &str = "proc_self_stat_fields_10_12_delta_bracketing_timer";
const USER_KERNEL_SOURCE: &str = "proc_self_stat_utime_stime_ticks_user_hz_100";
const CPU_CLOCK_SOURCE: &str = "clock_gettime_CLOCK_THREAD_PROCESS_CPUTIME_ID_via_extern_c";
const SCOPE: &str = "process_wide_delta_window_timer_start_to_stop";
const MI_INSTRUMENTATION: &str = "not_applicable_non_sefer_global_allocator";

fn die(msg: &str) -> ! {
    eprintln!("p624 global allocator judge: error: {msg}");
    std::process::exit(2);
}

fn opt_json(value: Option<u64>) -> String {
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

pub fn run_main() {
    let args: Vec<String> = std::env::args().collect();
    if !(4..=5).contains(&args.len()) {
        die("usage: <scenario> <arm> <seed> [scale]");
    }
    let (scenario_name, repeat) = match args[1].as_str() {
        SCENARIO_SINGLE => (SCENARIO_SINGLE, false),
        SCENARIO_REPEAT => (SCENARIO_REPEAT, true),
        _ => die("unknown scenario (expected realloc_x2_warm|realloc_x2_warm_repeat)"),
    };
    if args[2] != "mi" {
        die("mimalloc binary requires the arm argument \"mi\"");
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
    let repeat_chains: u64 = if repeat { REPEAT_CHAINS } else { 1 };
    let expected_ops = SINGLE_OPS * repeat_chains;

    workload::warmup(Scenario::ReallocX2Warm);
    if let Err(err) = proc_stats::sample() {
        die(&err);
    }
    let stats_pre = proc_stats::sample().unwrap_or_else(|err| die(&err));
    let (ops, wall_ns, checksum) = if repeat {
        run_repeated(seed, scale)
    } else {
        let timed = workload::run_timed(Scenario::ReallocX2Warm, seed, scale);
        (timed.ops, timed.wall_ns, timed.checksum)
    };
    let stats_post = proc_stats::sample().unwrap_or_else(|err| die(&err));
    let mem = proc_memstat::snapshot();

    if ops != expected_ops {
        die(&format!(
            "measured ops {ops} != expected {expected_ops} for {scenario_name}"
        ));
    }
    if wall_ns == 0 {
        die("measured workload produced zero wall time");
    }
    let (faults_minor, faults_major, user_ms, kernel_ms, thread_cpu_ns, process_cpu_ns) =
        split_stats(stats_pre, stats_post);
    let anon_huge_pages_kib = anon_huge_pages_kib();
    let peak_rss = match mem.peak_rss {
        Some(v) if v > 0 => v,
        _ => die("peak RSS unavailable"),
    };
    let ns_per_op = wall_ns as f64 / ops as f64;
    let window_mode = if repeat {
        "repeated_chain"
    } else {
        "single_chain"
    };
    let window_json = format!(
        r#"{{"mode":"{}","repeat_chains":{},"ops":{},"cache_budget_bytes":null}}"#,
        window_mode, repeat_chains, ops,
    );
    let pid = std::process::id();
    let os = std::env::consts::OS;
    let binary = "p624_global_allocator_mimalloc";
    let anon_json = match anon_huge_pages_kib {
        Some(v) => v.to_string(),
        None => "null".to_string(),
    };
    let config_json = concat!(
        r#"{"applicable":false,"knob":null,"requested_realloc_min_bytes":null,"#,
        r#""requested_min_bytes":null,"configured_at":null,"requested":null,"#,
        r#""resolved":null,"process":null,"config_conflicts_delta":null,"#,
        r#""tuple_conflicts_delta":null,"requested_source":null,"resolved_source":null,"#,
        r#""process_source":null}"#
    );
    let path_oracle_json = concat!(
        r#"{"observer_name":null,"observer_present":false,"observer_count":null,"#,
        r#""advice_applicable":false}"#
    );
    let counters_json = format!(
        concat!(
            r#"{{"realloc_calls":null,"realloc_inplace":null,"realloc_move_dest_small":null,"#,
            r#""realloc_move_dest_large_realloc_move":null,"realloc_move_dest_large_alloc":null,"#,
            r#""realloc_move_bytes":null,"realloc_move_origin_realloc_move":null,"#,
            r#""realloc_move_origin_alloc":null,"scope":"{}","instrumentation":"{}"}}"#
        ),
        SCOPE, MI_INSTRUMENTATION,
    );
    let record = format!(
        concat!(
            r#"{{"schema":"p617-global-allocator-record","schema_version":2,"#,
            r#""entrypoint":"installed_global_allocator","#,
            r#""scenario":"{}","arm":"mi","binary":"{}","global_allocator":"mimalloc::MiMalloc","#,
            r#""seed":{},"scale":{},"ops":{},"wall_ns":{},"ns_per_op":{:.4},"#,
            r#""peak_rss":{},"end_rss":{},"anon_huge_pages_kib":{},"checksum":{},"#,
            r#""window":{},"#,
            r#""faults_minor":{},"faults_major":{},"faults_scope":"{}","#,
            r#""user_ms":{},"kernel_ms":{},"user_kernel_source":"{}","#,
            r#""tick_ms":{},"thread_cpu_ns":{},"process_cpu_ns":{},"#,
            r#""cpu_clock_source":"{}","#,
            r#""process":{{"pid":{},"os":"{}","isolation":"one_arm_per_process","#,
            r#""binary":"{}","global_allocator":"mimalloc::MiMalloc"}},"#,
            r#""config":{},"#,
            r#""path_oracle":{},"#,
            r#""realloc_counters":{},"#,
            r#""realloc_advice_attempts":null,"realloc_advice_applicable":false}}"#
        ),
        scenario_name,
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
        path_oracle_json,
        counters_json,
    );
    println!("{record}");
}
