//! P454 mimalloc arm driver for the installed-`#[global_allocator]` judge.
//!
//! This is a SEPARATE binary from the Sefer arms: a process can install only
//! one `#[global_allocator]` static, and mimalloc must be that static in this
//! binary so the measured entry point is really `mimalloc::MiMalloc`. All
//! workload allocations go through `std::alloc::{alloc, realloc, dealloc}`
//! in the shared workload module. There are no Sefer observers in this
//! binary: config evidence, realloc counters and path-observer fields are
//! JSON `null` (never fabricated zeros).

#![allow(clippy::cast_precision_loss)]

use super::workload::{self, Scenario};

fn die(msg: &str) -> ! {
    eprintln!("p454 global allocator judge: error: {msg}");
    std::process::exit(2);
}

pub fn run_main() {
    let args: Vec<String> = std::env::args().collect();
    if !(4..=5).contains(&args.len()) {
        die("usage: <scenario> <arm> <seed> [scale]");
    }
    let scenario: Scenario = workload::parse_scenario(&args[1]).unwrap_or_else(|| {
        die("unknown scenario (expected realloc_x2_cold|realloc_x2_warm|realloc_x1p25|phase)")
    });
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

    workload::warmup(scenario);
    let timed = workload::run_timed(scenario, seed, scale);
    let mem = proc_memstat::snapshot();
    let peak_rss = match mem.peak_rss {
        Some(v) if v > 0 => v,
        _ => die("peak RSS unavailable"),
    };
    let ops = timed.ops;
    if ops == 0 || timed.wall_ns == 0 {
        die("measured workload produced zero ops or zero wall time");
    }
    let ns_per_op = timed.wall_ns as f64 / ops as f64;
    let pid = std::process::id();
    let os = std::env::consts::OS;
    let scenario_name = scenario.name();
    let record = format!(
        concat!(
            r#"{{"schema":"p454-global-allocator-record","schema_version":1,"#,
            r#""entrypoint":"installed_global_allocator","#,
            r#""scenario":"{}","arm":"mi","binary":"p454_global_allocator_mimalloc","#,
            r#""global_allocator":"mimalloc::MiMalloc","#,
            r#""seed":{},"scale":{},"ops":{},"wall_ns":{},"ns_per_op":{:.4},"#,
            r#""peak_rss":{},"end_rss":{},"checksum":{},"#,
            r#""process":{{"pid":{},"os":"{}","isolation":"one_arm_per_process","#,
            r#""binary":"p454_global_allocator_mimalloc","#,
            r#""global_allocator":"mimalloc::MiMalloc"}},"#,
            r#""config":{{"applicable":false,"knob":null,"requested_realloc_min_bytes":null,"#,
            r#""configured_at":null,"requested":null,"resolved":null,"process":null,"#,
            r#""config_conflicts_delta":null,"tuple_conflicts_delta":null,"#,
            r#""requested_source":null,"resolved_source":null,"process_source":null}},"#,
            r#""path_oracle":{{"observer_name":null,"observer_present":false,"#,
            r#""observer_count":null,"advice_applicable":false}},"#,
            r#""realloc_counters":{{"realloc_calls":null,"realloc_inplace":null,"#,
            r#""realloc_move_dest_small":null,"realloc_move_dest_large_realloc_move":null,"#,
            r#""realloc_move_dest_large_alloc":null,"realloc_move_bytes":null,"#,
            r#""realloc_move_origin_realloc_move":null,"realloc_move_origin_alloc":null,"#,
            r#""scope":"process_wide_delta_window_timer_start_to_stop","#,
            r#""instrumentation":"not_applicable_non_sefer_global_allocator"}},"#,
            r#""realloc_advice_attempts":null,"realloc_advice_applicable":false}}"#
        ),
        scenario_name,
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
    );
    println!("{record}");
}
