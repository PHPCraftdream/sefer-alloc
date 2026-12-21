#!/usr/bin/env python3
"""P624 deterministic synthetic fixtures (task #547; NOT measured data).

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2). Standard library only; no cargo, no measurements, no network.
Run with `python -B -I -X utf8`.

Generates compact synthetic `p617-global-allocator-record` v2 job series
(5 arms x FIXTURE_REPS=6 paired reps) for Job W (`realloc_x2_warm`) and Job R
(`realloc_x2_warm_repeat`, R = 1024 chains) plus the O5r/identity
`machine.txt` text. The synthetic numbers are a deterministic model, NEVER
measured data and never evidence; the selftest separately checks the frozen
slot constants (REPS=80, R=1024).

Subcommands (through p624_slot_tools.py):
  gen-fixtures OUTDIR   write all FIXTURE_CASES under OUTDIR/<case>/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import p624_slot_core as core  # noqa: E402

ARMS = core.ARMS
KNOB_ARMS = core.KNOB_ARMS
SCENARIO_W = core.SCENARIO_W
SCENARIO_R = core.SCENARIO_R
JOB_REPEAT = core.JOB_REPEAT
JOB_MODE = core.JOB_MODE
JOB_BUDGET = core.JOB_BUDGET
JOB_OPS = core.JOB_OPS
TICK_MS = core.TICK_MS
TICK_NS = core.TICK_NS

FIXTURE_REPS = 6

CLASS_9V74 = core.P609_WARM_CLASS
CLASS_7763 = "AMD EPYC 7763 64-Core Processor"

BASE_NS = {
    "sefer": 67378.7,
    "sefer_control": 67378.7,
    "sefer_rmmin1": 35260.6,
    "sefer_hpbmin1": 34636.6,
    "mi": 23227.5,
}
BASE_STIME = {
    "sefer": 60, "sefer_control": 60, "sefer_rmmin1": 30,
    "sefer_hpbmin1": 29, "mi": 21,
}
BASE_UTIME = {
    "sefer": 200, "sefer_control": 200, "sefer_rmmin1": 150,
    "sefer_hpbmin1": 150, "mi": 110,
}
BASE_FAULT_PER_CHAIN = {
    "sefer": 514, "sefer_control": 514, "sefer_rmmin1": 513,
    "sefer_hpbmin1": 513, "mi": 512,
}
BASE_ANON = {
    "sefer": 0, "sefer_control": 0, "sefer_rmmin1": 4096,
    "sefer_hpbmin1": 4096, "mi": 0,
}
BASE_PEAK = {
    "sefer": 5_000_000, "sefer_control": 5_000_000, "sefer_rmmin1": 7_000_000,
    "sefer_hpbmin1": 7_000_000, "mi": 20_000_000,
}

ZERO40 = "0" * 40
ZERO64 = "0" * 64


def kt_const(k):
    return lambda rep: k


def kt_cover(rep):
    """Low kernel-share variation chosen so the bootstrap CI covers 0.50
    at R=1024 and df=5 (tuned by selftest; NOT measured data)."""
    return 11 if rep % 2 == 0 else 10


def kt_near_x(rep):
    return 11


def machine_text(scenario, class_key, seed=1000, repeat="1"):
    """Complete synthetic O5r/identity machine.txt (LF). class_key None writes
    an empty `cpu_model: ` line and omits `cpu:`; O5r parse fails closed."""
    lines = [f"scenario: {scenario}"]
    if class_key is None:
        lines.append("cpu_model: ")
    else:
        lines.append(f"cpu_model: {class_key}")
        lines.append(f"cpu: {class_key} (4 logical cores)")
    lines += [
        "cpu_vcpus: 4",
        "cpu_flags: fpu vme de pse tsc msr pae mce cx8 apic sep mtrr pge mca cmov "
        "pat pse36 clflush mmx fxsr sse sse2 ht syscall nx",
        "cpu_microcode: 0x1",
        "kernel: Linux 6.8.0 synthetic x86_64 GNU/Linux",
        "THP enabled: always [madvise] never",
        "THP defrag: always defer defer+madvise [madvise] never",
        "NUMA: NUMA node(s): 1;NUMA node0 CPU(s): 0-3",
        "runner_image: ubuntu-24.04/synthetic",
        "features: production internals bench-internals",
        f"git HEAD: {ZERO40}",
        f"dispatch_seed: {seed}",
        f"repeat: {repeat}",
        "MemTotal: 16384000 kB",
        f"Cargo.lock SHA-256: {ZERO64}  Cargo.lock",
        "libmimalloc-sys: synthetic 0.1.0 (deterministic fixture; NOT a measurement)",
    ]
    return "\n".join(lines) + "\n"


def _synthetic_series(
    scenario,
    reps=FIXTURE_REPS,
    ns_mult=None,
    kt_fn=None,
    transfer=False,
    control_fail=False,
    coarse=False,
    schema_bad=False,
    fault_bad=False,
    observer_zero=False,
    pid_base=10000,
):
    """Deterministic synthetic record series for one P624 scenario."""
    ns_mult = dict(ns_mult or {})
    if control_fail:
        ns_mult["sefer_control"] = ns_mult.get("sefer_control", 1.0) * 1.05
    if coarse:
        for arm in ARMS:
            ns_mult[arm] = ns_mult.get(arm, 1.0) * 0.05
    kt_fn = kt_fn or kt_const(16)
    repeat = JOB_REPEAT[scenario]
    mode = JOB_MODE[scenario]
    budget = JOB_BUDGET[scenario]
    ops = JOB_OPS[scenario]
    pid = pid_base
    records = []
    schema_bad_done = False
    fault_bad_done = False
    sizes, _ = core.p609.chain_steps(*core.p609.SCENARIO_CHAIN[core.BASE_SCENARIO])
    for rep in range(1, reps + 1):
        seed = rep * 7 + 3
        checksum = 900_000 + rep
        variation = 1.0 + 0.001 * ((rep % 5) - 2)
        for arm in ARMS:
            pid += 1
            binary, allocator = core.ARM_META[scenario][arm]
            ns_base = BASE_NS[arm] * ns_mult.get(arm, 1.0) * variation
            wall_ns = max(1, int(round(ns_base * ops)))
            ns_per_op = wall_ns / ops
            stime_mi = 21 + (rep % 3)
            if arm == "sefer_hpbmin1":
                stime = stime_mi + kt_fn(rep)
            elif arm == "mi":
                stime = stime_mi
            else:
                stime = BASE_STIME[arm] + (rep % 3)
            utime = BASE_UTIME[arm] + (rep % 5)
            thread_cpu_ns = (stime + utime) * TICK_NS + rep * 1000
            process_cpu_ns = thread_cpu_ns + 5_000_000 + rep
            faults_minor = BASE_FAULT_PER_CHAIN[arm] * repeat + (rep % 3)
            faults_major = 0
            peak_rss = BASE_PEAK[arm] + rep * 64
            counters_inplace = 3 * repeat
            counters_move_large_rm = 2 * repeat
            counters_move_small = 11 * repeat
            if transfer and scenario == SCENARIO_R:
                counters_inplace = 4 * repeat
                counters_move_large_rm = 1 * repeat
                counters_move_small = 11 * repeat
            steps = 16 * repeat
            move_bytes = (sum(sizes) + 11 * 64) * repeat
            if arm == "mi":
                config = {key: None for key in core.CONFIG_KEYS}
                config["applicable"] = False
                path_oracle = {
                    "observer_name": None,
                    "observer_present": False,
                    "observer_count": None,
                    "advice_applicable": False,
                }
                counters = {key: None for key in core.COUNTER_KEYS}
                counters["scope"] = core.SCOPE
                counters["instrumentation"] = core.MI_INSTRUMENTATION
                advice_attempts = None
                advice_applicable = False
            else:
                expected_min, knob_val = core.ARM_TUPLE[arm]
                expected_tuple = core._expected_tuple(expected_min, knob_val)
                config = {
                    "applicable": True,
                    "knob": core.ARM_KNOB[arm],
                    "requested_realloc_min_bytes": knob_val,
                    "requested_min_bytes": expected_min,
                    "configured_at": core.CONFIGURED_AT,
                    "requested": dict(expected_tuple),
                    "resolved": dict(expected_tuple),
                    "process": dict(expected_tuple),
                    "config_conflicts_delta": 0,
                    "tuple_conflicts_delta": 0,
                    "requested_source": "independent_expected_tuple_literal",
                    "resolved_source": "LargeCacheConfig::dbg_resolved_thp_tuple",
                    "process_source": "ThpRuntime::current",
                }
                knob_arm = arm in KNOB_ARMS
                advice_attempts = repeat if knob_arm else 0
                if observer_zero and knob_arm:
                    advice_attempts = 0
                advice_applicable = knob_arm
                path_oracle = {
                    "observer_name": core.OBSERVER_NAME,
                    "observer_present": True,
                    "observer_count": advice_attempts,
                    "advice_applicable": advice_applicable,
                }
                counters = {
                    "realloc_calls": steps,
                    "realloc_inplace": counters_inplace,
                    "realloc_move_dest_small": counters_move_small,
                    "realloc_move_dest_large_realloc_move": counters_move_large_rm,
                    "realloc_move_dest_large_alloc": 0,
                    "realloc_move_bytes": move_bytes,
                    "realloc_move_origin_realloc_move": counters_move_large_rm + counters_move_small,
                    "realloc_move_origin_alloc": 0,
                    "scope": core.SCOPE,
                    "instrumentation": core.SEFER_INSTRUMENTATION,
                }
            rec = {
                "rep": rep,
                "schema": core.SCHEMA,
                "schema_version": core.SCHEMA_VERSION,
                "entrypoint": core.ENTRYPOINT,
                "scenario": scenario,
                "arm": arm,
                "binary": binary,
                "global_allocator": allocator,
                "seed": seed,
                "scale": 1,
                "ops": ops,
                "wall_ns": wall_ns,
                "ns_per_op": ns_per_op,
                "peak_rss": peak_rss,
                "end_rss": peak_rss - 1024,
                "anon_huge_pages_kib": BASE_ANON[arm],
                "checksum": checksum,
                "window": {
                    "mode": mode,
                    "repeat_chains": repeat,
                    "ops": ops,
                    "cache_budget_bytes": None if arm == "mi" else budget,
                },
                "faults_minor": faults_minor,
                "faults_major": faults_major,
                "faults_scope": core.FAULTS_SCOPE,
                "user_ms": utime * TICK_MS,
                "kernel_ms": stime * TICK_MS,
                "user_kernel_source": core.USER_KERNEL_SOURCE,
                "tick_ms": core.TICK_MS_CONST,
                "thread_cpu_ns": thread_cpu_ns,
                "process_cpu_ns": process_cpu_ns,
                "cpu_clock_source": core.CPU_CLOCK_SOURCE,
                "process": {
                    "pid": pid,
                    "os": "linux",
                    "isolation": "one_arm_per_process",
                    "binary": binary,
                    "global_allocator": allocator,
                },
                "config": config,
                "path_oracle": path_oracle,
                "realloc_counters": counters,
                "realloc_advice_attempts": advice_attempts,
                "realloc_advice_applicable": advice_applicable,
            }
            if schema_bad and arm == "sefer" and not schema_bad_done:
                rec["schema"] = "p609-global-allocator-record"
                rec["schema_version"] = 1
                schema_bad_done = True
            if fault_bad and arm == "sefer_hpbmin1" and not fault_bad_done:
                rec["faults_minor"] = -1
                fault_bad_done = True
            records.append(rec)
    return records


def make_task_series(side, reps=FIXTURE_REPS, **kwargs):
    """Convenience wrapper: side 'W' or 'R' -> synthetic series."""
    if side == "W":
        scenario = SCENARIO_W
    elif side == "R":
        scenario = SCENARIO_R
    else:
        core.fail(f"make_task_series: invalid side {side!r} (expected 'W' or 'R')")
    return _synthetic_series(scenario, reps, **kwargs)


# case -> (warm_opt, repeat_opt, warm_class, repeat_class)
FIXTURE_CASES = {
    "pass": ({}, {"kt_fn": kt_const(16)}, CLASS_9V74, CLASS_9V74),
    "x_9v74": ({}, {"kt_fn": kt_const(11)}, CLASS_9V74, CLASS_9V74),
    "y_9v74": ({}, {"kt_fn": kt_const(6)}, CLASS_9V74, CLASS_9V74),
    "zprime_9v74": ({}, {"kt_fn": kt_cover}, CLASS_9V74, CLASS_9V74),
    "d_ii_9v74": (
        {"ns_mult": {"sefer_hpbmin1": 0.6}},
        {"kt_fn": kt_const(16)},
        CLASS_9V74,
        CLASS_9V74,
    ),
    "d_ii_other": (
        {"ns_mult": {"sefer_hpbmin1": 0.6}},
        {"kt_fn": kt_const(16)},
        CLASS_7763,
        CLASS_7763,
    ),
    "void": ({}, {"observer_zero": True}, CLASS_9V74, CLASS_9V74),
    "zprime_coarse": ({}, {"kt_fn": kt_const(16), "coarse": True}, CLASS_9V74, CLASS_9V74),
    "zprime_transfer": ({}, {"kt_fn": kt_const(16), "transfer": True}, CLASS_9V74, CLASS_9V74),
    "control_fail": ({}, {"kt_fn": kt_const(16), "control_fail": True}, CLASS_9V74, CLASS_9V74),
    "invalid_v1_schema": (
        {"schema_bad": True},
        {"kt_fn": kt_const(16)},
        CLASS_9V74,
        CLASS_9V74,
    ),
    "invalid_fault_decrease": (
        {},
        {"kt_fn": kt_const(16), "fault_bad": True},
        CLASS_9V74,
        CLASS_9V74,
    ),
    "invalid_class": ({}, {"kt_fn": kt_const(16)}, None, None),
}


def _write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def generate_case(case, target):
    """Write one case under target/<case>/ (4 deterministic files, LF)."""
    warm_opt, repeat_opt, warm_class, repeat_class = FIXTURE_CASES[case]
    warm = _synthetic_series(SCENARIO_W, FIXTURE_REPS, pid_base=10000, **warm_opt)
    repeat = _synthetic_series(SCENARIO_R, FIXTURE_REPS, pid_base=20000, **repeat_opt)
    dst = Path(target) / case
    dst.mkdir(parents=True, exist_ok=True)
    for name, rows in (("warm.jsonl", warm), ("repeat.jsonl", repeat)):
        with open(dst / name, "w", encoding="utf-8", newline="\n") as fh:
            for rec in rows:
                fh.write(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")
    _write_text(dst / "warm.machine.txt", machine_text(SCENARIO_W, warm_class))
    _write_text(dst / "repeat.machine.txt", machine_text(SCENARIO_R, repeat_class))


def gen_fixtures(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for case in FIXTURE_CASES:
        generate_case(case, out)
    print(f"p624 fixtures written: {len(FIXTURE_CASES)} cases under {out}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "gen-fixtures":
        gen_fixtures(sys.argv[2])
    else:
        print(
            "usage: p624_slot_fixtures.py gen-fixtures OUTDIR",
            file=sys.stderr,
        )
        raise SystemExit(2)
