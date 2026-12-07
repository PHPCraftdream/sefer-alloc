//! Report/output module split out of enabled.rs (behavior-preserving, #323).
use super::census::{census_positive_control, census_replica};
use super::*;
fn config_json(cli: &Cli, line: (Option<usize>, Option<String>), pins: &[PinRec]) -> Value {
    let sefer_cfg = if cli.arm == Arm::Sefer {
        json!({
            "requested": "SeferAlloc::new() (plain production static, no overrides)", "resolved": null,
            "resolved_unavailable_reason": "no public runtime config readback in this build (readback APIs are internals/alloc-decommit gated); the requested static is verifiable at compile time",
            "stats_foreign_or_unroutable_frees_note": "failed-route counter only; never reported as successful foreign frees",
        })
    } else {
        Value::Null
    };
    let mi_cfg = if cli.arm == Arm::Mi {
        json!({ "version": null, "unavailable_reason": "the mimalloc Rust crate exposes no version getter; the resolved Cargo.lock rev is build-time metadata not read back here" })
    } else {
        Value::Null
    };
    let sys_cfg = if cli.arm == Arm::Sys {
        json!("std::alloc::System")
    } else {
        Value::Null
    };
    let pin_list: Vec<Value> = pins.iter().map(|r| json!({
        "requested_cpu": r.requested, "readback_cpus": r.readback, "unavailable_reason": r.reason.clone().map(|s| json!(s)).unwrap_or(Value::Null),
    })).collect();
    json!({
        "entry": "direct:GlobalAlloc::{alloc,dealloc}", "arm": cli.arm.name(), "sefer": sefer_cfg,
        "versions": {
            "sefer_crate": if cli.arm == Arm::Sefer { json!(env!("CARGO_PKG_VERSION")) } else { Value::Null },
            "mimalloc_crate": mi_cfg, "system": sys_cfg,
        },
        "thp": thp_report(),
        "line_size": {
            "value": line.0,
            "source": if line.0.is_some() { json!("linux:/sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size") } else { Value::Null },
            "fallback_used": if line.0.is_none() { json!(LINE_FALLBACK) } else { Value::Null },
            "unavailable_reason": line.1.map(|s| json!(s)).unwrap_or(Value::Null),
        },        "pinning": { "supported": pins.iter().all(|r| r.reason.is_none()), "workers": pin_list },
    })
}

/// Checksum + trace_hash over completed lifecycles in logical-ID order.
fn fold_results(tables: &Tables, n: usize, size_fn: impl Fn(usize) -> u64) -> (String, String) {
    let mut chk = 0u64;
    let mut th = FNV_OFFSET;
    for (id, slot) in tables.value.iter().take(n).enumerate() {
        let v = slot.load(Ordering::Relaxed);
        if v == EMPTY {
            die(&format!(
                "payload {id} never completed (no lifecycle value)"
            ));
        }
        chk = chk.wrapping_mul(FNV_PRIME).wrapping_add(v ^ id as u64);
        for w in [size_fn(id), v] {
            for b in w.to_be_bytes() {
                th = (th ^ u64::from(b)).wrapping_mul(FNV_PRIME);
            }
        }
    }
    (chk.to_string(), format!("fnv64:{th:016x}"))
}

/// Time-mode counts come from the validated fixed-work plan.
fn planned_counts(cli: &Cli) -> Counters {
    match cli.case {
        Case::Xmalloc => {
            let calls = u64::from(cli.variant != Variant::Queue) * PAYLOADS as u64;
            // Queue transports IDs only: zero allocator calls, zero byte writes.
            let writes: u64 = if cli.variant == Variant::Queue {
                0
            } else {
                (0..PAYLOADS)
                    .map(|id| x_size(cli, id).min(128) as u64)
                    .sum()
            };
            Counters {
                alloc: calls,
                free: calls,
                remote_free: u64::from(cli.variant == Variant::Remote) * PAYLOADS as u64,
                write_ops: writes,
                units: PAYLOADS as u64,
            }
        }
        Case::CacheScratch | Case::CacheThrash => {
            let sweeps = (4096 / cli.threads).max(1) as u64;
            let gifts = u64::from(cli.case == Case::CacheScratch) * cli.threads as u64;
            let cycles = cli.threads as u64 * ROUNDS;
            // Coordinator gifts freed by role-distinct workers: remote = T for
            // cache-scratch.
            Counters {
                alloc: gifts + cycles,
                free: gifts + cycles,
                remote_free: u64::from(cli.case == Case::CacheScratch) * cli.threads as u64,
                write_ops: cycles * cli.bytes.unwrap_or(0) as u64 * sweeps,
                units: cycles,
            }
        }
    }
}
fn counts_json(c: &Counters) -> Value {
    json!({"alloc": c.alloc, "free": c.free, "remote_free": c.remote_free, "write_ops": c.write_ops,
           "work_units": c.units})
}
pub(crate) fn run_main() {
    let cli = parse_cli();
    let (line, line_reason) = detect_line_size();
    let effective_line = line.unwrap_or(LINE_FALLBACK);
    let tables = Tables::new(cli.threads);
    let (observed, timed_ns, full_ns, checksum, trace_hash, oracle, pins) = match cli.case {
        Case::Xmalloc => {
            let (c, timed, full) = run_cell(&cli, &tables, effective_line);
            let (chk, th) = fold_results(&tables, PAYLOADS, |id| x_size(&cli, id) as u64);
            let oracle = if cli.mode == Mode::Oracle {
                let expected = if cli.variant == Variant::Remote {
                    PAYLOADS as u64
                } else {
                    0
                };
                json!({
                    "foreign_free_observed": c.remote_free, "foreign_free_expected": expected,
                    "foreign_free_consistent": c.remote_free == expected, "line_census": null,
                    "note": "foreign-free counts are role-distinct counts at the dealloc call site; SeferAlloc::stats().foreign_or_unroutable_frees (failed routes) is deliberately NOT used",
                })
            } else {
                Value::Null
            };
            (
                c,
                timed,
                full,
                chk,
                th,
                oracle,
                tables.pin.lock().unwrap().clone(),
            )
        }
        Case::CacheScratch | Case::CacheThrash => {
            let (c, timed, full) = run_cell(&cli, &tables, effective_line);
            let bytes = cli.bytes.unwrap_or(1);
            let (chk, th) = fold_results(&tables, cli.threads * ROUNDS as usize, |_| bytes as u64);
            let oracle = if cli.mode == Mode::Oracle {
                let isolated = cli.variant == Variant::LineIsolated;
                let workload = census_replica(&cli, effective_line, isolated);
                let negative = if isolated {
                    workload
                } else {
                    census_replica(&cli, effective_line, true)
                };
                let positive = census_positive_control(&cli, effective_line);
                let rem = if cli.case == Case::CacheScratch {
                    cli.threads as u64
                } else {
                    0
                };
                json!({
                    "foreign_free_observed": c.remote_free, "foreign_free_expected": rem,
                    "foreign_free_consistent": c.remote_free == rem,
                    "line_census": {
                        "line_granularity_bytes": effective_line, "detected_line_size": line,
                        "rounds": workload.rounds, "multiwriter_lines_total": workload.multiwriter_lines,
                        "max_writers_on_a_line": workload.max_writers,
                        "note": "native-layout zero sharing is a valid result, not an oracle failure",
                    },
                    "negative_control": { "variant": "line-isolated", "rounds": negative.rounds,
                        "multiwriter_lines_total": negative.multiwriter_lines,
                        "max_writers_on_a_line": negative.max_writers },
                    "positive_control": { "allocator_independent": true, "rounds": positive.rounds,
                        "multiwriter_lines_total": positive.multiwriter_lines,
                        "max_writers_on_a_line": positive.max_writers },
                })
            } else {
                Value::Null
            };
            (
                c,
                timed,
                full,
                chk,
                th,
                oracle,
                tables.pin.lock().unwrap().clone(),
            )
        }
    };
    let final_counts = if cli.mode == Mode::Time {
        planned_counts(&cli)
    } else {
        observed
    };
    if cli.mode == Mode::Oracle {
        let plan = planned_counts(&cli);
        // `free` = every dealloc (remote frees are a subset, never added on
        // top); conservation is free == alloc, remote_free ≤ free, == plan.
        assert_eq!(
            final_counts.free, final_counts.alloc,
            "oracle conservation: frees (incl. remote) must equal allocs"
        );
        assert!(
            final_counts.remote_free <= final_counts.free,
            "oracle conservation: remote_free must be a subset of free"
        );
        assert_eq!(
            final_counts.remote_free, plan.remote_free,
            "oracle remote_free must equal the plan"
        );
        assert_eq!(
            final_counts.units, plan.units,
            "oracle units must equal the plan"
        );
        assert_eq!(
            final_counts.write_ops, plan.write_ops,
            "oracle write_ops must equal the plan"
        );
        assert_eq!(
            final_counts.alloc, plan.alloc,
            "oracle alloc count must equal the plan"
        );
    }
    let (unit, recipe, shape_json, bytes_json) = match cli.case {
        Case::Xmalloc => (
            "completed_payload",
            "xfer-fixed-v1",
            json!(cli.shape.map(|s| if s == Shape::Fixed64 {
                "fixed64"
            } else {
                "mixed"
            })),
            Value::Null,
        ),
        _ => (
            "worker_replacement_cycle",
            "hoard-write-v1",
            Value::Null,
            json!(cli.bytes),
        ),
    };
    let variant_name = |v: Variant| match v {
        Variant::Remote => "remote",
        Variant::Local => "local",
        Variant::Queue => "queue",
        Variant::NativeLayout => "native-layout",
        Variant::LineIsolated => "line-isolated",
    };
    let case_name = |c: Case| match c {
        Case::Xmalloc => "xmalloc",
        Case::CacheScratch => "cache-scratch",
        _ => "cache-thrash",
    };
    let record = json!({
        "schema": "p321/1", "case": case_name(cli.case), "recipe": recipe,
        "variant": variant_name(cli.variant), "shape": shape_json, "T": cli.threads,
        "bytes": bytes_json, "arm": cli.arm.name(), "seed": cli.seed.to_string(),
        "cell_id": cli.cell_id,
        "mode": match cli.mode { Mode::Time => "time", Mode::Oracle => "oracle" },
        "unit": unit, "counts": counts_json(&final_counts),
        "timed_ns": timed_ns, "full_ns": full_ns, "checksum": checksum,
        "trace_hash": trace_hash, "oracle": oracle,
        "config": config_json(&cli, (line, line_reason), &pins),
    });
    println!("{record}");
}
