#!/usr/bin/env python3
"""P617 installed-global-allocator kernel/fault split slot tools (task #539).

Design: docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md
(parent card 165). Slot: docs/perf/p617/p617_slot.yml (manual-only, docs-tree
only). Standard library only; no cargo, no measurements, no network. Run with
`python -B -I -X utf8`.

IMPORTED (frozen modules, never copied):
  - docs/perf/p609/p609_slot_tools.py: Fail/fail, strict_json_loads, key-set
    helpers, tcrit_975, _ratio_ci (paired geometric-mean log-ratio 95%
    Student-t interval), chain_steps / n_steps / n_large_steps / SMALL_MAX
    (derived from the frozen workload, never hardcoded);
  - docs/perf/p610/p610_slot_tools.py: parse_raw (zero or more
    `RESULT key=value` preamble lines + EXACTLY ONE final JSON record,
    fail-closed).

New for P617 (design sections 1.5, 2.3, 3):
  - v2 schema `p617-global-allocator-record`, schema_version 2; v1 schemas
    (p609/p454) are rejected fail-closed;
  - oracles O1 (R26-4 config + window budget readback), O2 (knob-arm
    fresh-advice attempts == 1 per chain: == 1 in Job W, == 512 in Job R;
    plain sefer arms recorded, not gated), O3 (derived path census:
    realloc_calls == 16 * repeat_chains, inplace +
    move_dest_large_realloc_move == 5 * repeat_chains, move identity; judge
    reads the realloc counters immediately after the timed region and the post
    proc_stats snapshot after them, so the window census is the workload only
    (the +4/window contamination of run 50677777549 is rejected)), O4
    (v2 field oracles: window, exact faults/CPU fields, same-rep
    seed/ops/checksum pairing across all 5 arms);
  - paired kernel-time share of the `sefer_hpbmin1 - mi` residual:
    S = 10 ms * sum_i d_stime_ticks_i / sum_i d_wall_ns_i over the 80 paired
    reps, with a deterministic paired bootstrap (10,000 resamples, fixed
    splitmix64 seed 617, linear-interpolation 2.5%/97.5% percentiles);
  - adequacy gates (median repeated-window wall >= 100 ms per arm; bootstrap
    CI width <= 0.20), regime-SHAPE gate (Job R per-chain medians of
    realloc_inplace / realloc_move_dest_large_realloc_move /
    realloc_move_dest_small equal the Job W per-rep medians for every Sefer
    arm, exact rational comparison), repeated-window residual reproduction
    (sefer_hpbmin1/mi upper > 1.10);
  - letter priority (frozen): D is evaluated FIRST on Job W and suppresses
    X/Y/Z'; otherwise prerequisites -> X (S_lo >= 0.50) / Y (S_hi < 0.50) /
    Z' (any prerequisite fails or the interval covers 0.50).

Subcommands:
  validate RAW.jsonl SCENARIO KIND REPS
  reduce RAW.jsonl SCENARIO KIND REPS          (single-job tables)
  reduce --both WARM_RAW.jsonl REPEAT_RAW.jsonl REPS
                                                (full D-first X/Y/Z' verdict)
  collect SCENARIO OUTDIR [REPS]
  identity DIR SCENARIO
  gen-fixtures OUTDIR
  --selftest
  --emul
"""

from __future__ import annotations

import json
import math
import os
import statistics
import sys
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent / "p609"))
sys.path.insert(0, str(_HERE.parent / "p610"))
import p609_slot_tools as p609  # noqa: E402  (frozen P609 tooling, imported)
import p610_slot_tools as p610  # noqa: E402  (frozen P610 parse_raw, imported)

Fail = p609.Fail
fail = p609.fail
_is_int = p609._is_int
_is_finite_num = p609._is_finite_num
_keys_exact = p609._keys_exact
strict_json_loads = p609.strict_json_loads
tcrit_975 = p609.tcrit_975
ratio_ci = p609._ratio_ci

SCHEMA = "p617-global-allocator-record"
SCHEMA_VERSION = 2
ENTRYPOINT = p609.ENTRYPOINT
ARMS = ("sefer", "sefer_control", "sefer_rmmin1", "sefer_hpbmin1", "mi")
SEFER_ARMS = ("sefer", "sefer_control", "sefer_rmmin1", "sefer_hpbmin1")
KNOB_ARMS = ("sefer_rmmin1", "sefer_hpbmin1")
PLAIN_ARMS = ("sefer", "sefer_control")
REPS = 80
REPEAT_CHAINS = 512
SCENARIO_W = "realloc_x2_warm"
SCENARIO_R = "realloc_x2_warm_repeat"
TIMING_SCENARIOS = (SCENARIO_W, SCENARIO_R)
JOB_INDEX = {SCENARIO_W: 0, SCENARIO_R: 1}
JOB_REPEAT = {SCENARIO_W: 1, SCENARIO_R: REPEAT_CHAINS}
JOB_MODE = {SCENARIO_W: "single_chain", SCENARIO_R: "repeated_chain"}
JOB_BUDGET = {SCENARIO_W: 268435456, SCENARIO_R: 4194304}
BASE_SCENARIO = "realloc_x2_warm"
MIB = 1 << 20
REALLOC_MIN_BYTES = MIB
DEFAULT_MIN_BYTES = 8 * MIB

# ---- frozen decision thresholds (design section 3; BEFORE any data) -------
WIN_UPPER = 0.90
GAP_UPPER = 1.10
CONTROL_WINDOW = (0.98, 1.02)
KERNEL_SHARE_HALF = 0.50
BOOTSTRAP_RESAMPLES = 10000
BOOTSTRAP_SEED = 617
ADEQUACY_MIN_WALL_NS = 100_000_000
ADEQUACY_MAX_CI_WIDTH = 0.20
TICK_MS = 10
TICK_NS = TICK_MS * 1_000_000
REPEAT_OBS = 512
P609_REFERENCE = {
    "sefer_hpbmin1/sefer": (0.5121, 0.5069, 0.5173),
    "sefer_hpbmin1/mi": (1.4602, 1.4139, 1.5081),
    "sefer/mi": (2.8516, 2.7625, 2.9435),
}
EXPECTED_RATIO_PAIRS = (
    ("sefer_control", "sefer", "control anchor"),
    ("sefer_hpbmin1", "sefer", "primary"),
    ("sefer_hpbmin1", "sefer_rmmin1", "context"),
    ("sefer_rmmin1", "sefer", "context"),
    ("sefer", "mi", "context"),
    ("sefer_hpbmin1", "mi", "primary"),
)

OBSERVER_NAME = "fresh_advice_realloc_move_attempts"
SCOPE = "process_wide_delta_window_timer_start_to_stop"
SEFER_INSTRUMENTATION = "bench_internals_on_times_include_overhead"
MI_INSTRUMENTATION = "not_applicable_non_sefer_global_allocator"
CONFIGURED_AT = "global_allocator_static_init_before_first_allocation"
FAULTS_SCOPE = "proc_self_stat_fields_10_12_delta_bracketing_timer"
USER_KERNEL_SOURCE = "proc_self_stat_utime_stime_ticks_user_hz_100"
CPU_CLOCK_SOURCE = "clock_gettime_CLOCK_THREAD_PROCESS_CPUTIME_ID_via_extern_c"
TICK_MS_CONST = 10

COUNTER_KEYS = p609.COUNTER_KEYS
COUNTER_OBJ_KEYS = p609.COUNTER_OBJ_KEYS
PROCESS_KEYS = p609.PROCESS_KEYS
PATH_KEYS = set(p609.PATH_KEYS)
TUPLE_KEYS = p609.TUPLE_KEYS
CONFIG_KEYS = {
    "applicable", "knob", "requested_realloc_min_bytes", "requested_min_bytes",
    "configured_at", "requested", "resolved", "process",
    "config_conflicts_delta", "tuple_conflicts_delta", "requested_source",
    "resolved_source", "process_source",
}
WINDOW_KEYS = {"mode", "repeat_chains", "ops", "cache_budget_bytes"}
TOP_KEYS = {
    "rep", "schema", "schema_version", "entrypoint", "scenario", "arm",
    "binary", "global_allocator", "seed", "scale", "ops", "wall_ns",
    "ns_per_op", "peak_rss", "end_rss", "anon_huge_pages_kib", "checksum",
    "window", "faults_minor", "faults_major", "faults_scope", "user_ms",
    "kernel_ms", "user_kernel_source", "tick_ms", "thread_cpu_ns",
    "process_cpu_ns", "cpu_clock_source", "process", "config",
    "path_oracle", "realloc_counters", "realloc_advice_attempts",
    "realloc_advice_applicable",
}

ARM_META = {
    SCENARIO_W: {
        "sefer": ("p617_global_allocator_sefer", "SeferAlloc"),
        "sefer_control": ("p617_global_allocator_sefer", "SeferAlloc"),
        "sefer_rmmin1": ("p617_global_allocator_sefer_rmmin1", "SeferAlloc"),
        "sefer_hpbmin1": ("p617_global_allocator_sefer_hpbmin1", "SeferAlloc"),
        "mi": ("p617_global_allocator_mimalloc", "mimalloc::MiMalloc"),
    },
    SCENARIO_R: {
        "sefer": ("p617_global_allocator_sefer_b4m", "SeferAlloc"),
        "sefer_control": ("p617_global_allocator_sefer_b4m", "SeferAlloc"),
        "sefer_rmmin1": ("p617_global_allocator_sefer_rmmin1_b4m", "SeferAlloc"),
        "sefer_hpbmin1": ("p617_global_allocator_sefer_hpbmin1_b4m", "SeferAlloc"),
        "mi": ("p617_global_allocator_mimalloc", "mimalloc::MiMalloc"),
    },
}
ARM_TUPLE = {
    "sefer": (DEFAULT_MIN_BYTES, None),
    "sefer_control": (DEFAULT_MIN_BYTES, None),
    "sefer_rmmin1": (DEFAULT_MIN_BYTES, REALLOC_MIN_BYTES),
    "sefer_hpbmin1": (REALLOC_MIN_BYTES, None),
}
ARM_KNOB = {
    "sefer": "huge_page_realloc_min_bytes",
    "sefer_control": "huge_page_realloc_min_bytes",
    "sefer_rmmin1": "huge_page_realloc_min_bytes",
    "sefer_hpbmin1": "huge_page_block_min_bytes",
}


def order_for(scenario, rep):
    """P609 rotation generalized to 5 arms: (rep + job_index + k) % 5."""
    si = JOB_INDEX[scenario]
    return [ARMS[(rep + si + k) % len(ARMS)] for k in range(len(ARMS))]


def expected_block(scenario, reps=REPS):
    out = []
    for rep in range(1, reps + 1):
        for pos, label in enumerate(order_for(scenario, rep), 1):
            out.append((rep, pos, label))
    return out


def n_steps(scenario):
    repeat = JOB_REPEAT[scenario]
    return p609.chain_steps(*p609.SCENARIO_CHAIN[BASE_SCENARIO])[1] * repeat


def n_large_steps(scenario):
    repeat = JOB_REPEAT[scenario]
    return p609.n_large_steps(BASE_SCENARIO) * repeat


JOB_OPS = {
    SCENARIO_W: p609.SCENARIO_OPS[BASE_SCENARIO],
    SCENARIO_R: p609.SCENARIO_OPS[BASE_SCENARIO] * REPEAT_CHAINS,
}


# ---------------------------------------------------------------- validation
def _expected_tuple(min_bytes, knob):
    return {
        "mode": "Always",
        "min_bytes": min_bytes,
        "budget_bytes": 0,
        "gradient": "CAUTIOUS",
        "extent": "PayloadPrefix",
        "origins": "Both",
        "huge_page_realloc_min_bytes": knob,
    }


def _check_window(rec, arm, scenario, pid_label):
    window = rec["window"]
    _keys_exact(window, WINDOW_KEYS, f"{pid_label}: window")
    if window["mode"] != JOB_MODE[scenario]:
        fail(f"{pid_label}: window.mode {window['mode']!r} != {JOB_MODE[scenario]!r}")
    if not _is_int(window["repeat_chains"]) or window["repeat_chains"] != JOB_REPEAT[scenario]:
        fail(f"{pid_label}: window.repeat_chains {window['repeat_chains']!r} != {JOB_REPEAT[scenario]}")
    if not _is_int(window["ops"]) or window["ops"] != JOB_OPS[scenario]:
        fail(f"{pid_label}: window.ops {window['ops']!r} != {JOB_OPS[scenario]}")
    budget = window["cache_budget_bytes"]
    if arm == "mi":
        if budget is not None:
            fail(f"{pid_label}: mi window.cache_budget_bytes must be null, got {budget!r}")
    else:
        if not _is_int(budget) or budget != JOB_BUDGET[scenario]:
            fail(
                f"{pid_label}: {arm} window.cache_budget_bytes {budget!r} != "
                f"{JOB_BUDGET[scenario]} for {scenario}"
            )


def _check_split_fields(rec, pid_label):
    if rec["faults_scope"] != FAULTS_SCOPE:
        fail(f"{pid_label}: faults_scope mismatch")
    if rec["user_kernel_source"] != USER_KERNEL_SOURCE:
        fail(f"{pid_label}: user_kernel_source mismatch")
    if rec["cpu_clock_source"] != CPU_CLOCK_SOURCE:
        fail(f"{pid_label}: cpu_clock_source mismatch")
    if not _is_int(rec["tick_ms"]) or rec["tick_ms"] != TICK_MS_CONST:
        fail(f"{pid_label}: tick_ms must be integer {TICK_MS_CONST}")
    os_name = rec["process"]["os"]
    fields = (
        "faults_minor", "faults_major", "user_ms", "kernel_ms",
        "thread_cpu_ns", "process_cpu_ns", "anon_huge_pages_kib",
    )
    if os_name == "linux":
        for field in fields:
            val = rec[field]
            if not _is_int(val) or val < 0:
                fail(f"{pid_label}: Linux {field} must be a nonnegative integer, got {val!r}")
        for field in ("user_ms", "kernel_ms"):
            if rec[field] % TICK_MS_CONST != 0:
                fail(f"{pid_label}: {field} must be a multiple of tick_ms={TICK_MS_CONST}")
    else:
        for field in fields:
            if rec[field] is not None:
                fail(f"{pid_label}: non-Linux {field} must be null, got {rec[field]!r}")


def _check_config(rec, arm, pid_label):
    cfg = rec["config"]
    _keys_exact(cfg, CONFIG_KEYS, f"{pid_label}: config")
    if arm == "mi":
        if cfg["applicable"] is not False:
            fail(f"{pid_label}: mi config.applicable must be false")
        for key in sorted(CONFIG_KEYS - {"applicable"}):
            if cfg[key] is not None:
                fail(f"{pid_label}: mi config.{key} must be null")
        return
    if cfg["applicable"] is not True:
        fail(f"{pid_label}: {arm} config.applicable must be true")
    expected_min, expected_knob = ARM_TUPLE[arm]
    if cfg["knob"] != ARM_KNOB[arm]:
        fail(f"{pid_label}: config.knob must name {ARM_KNOB[arm]}")
    if cfg["requested_realloc_min_bytes"] != expected_knob:
        fail(f"{pid_label}: config.requested_realloc_min_bytes mismatch")
    if cfg["requested_min_bytes"] != expected_min:
        fail(f"{pid_label}: config.requested_min_bytes mismatch")
    if cfg["configured_at"] != CONFIGURED_AT:
        fail(f"{pid_label}: config.configured_at mismatch")
    if cfg["requested_source"] != "independent_expected_tuple_literal":
        fail(f"{pid_label}: config.requested_source mismatch")
    if cfg["resolved_source"] != "LargeCacheConfig::dbg_resolved_thp_tuple":
        fail(f"{pid_label}: config.resolved_source mismatch")
    if cfg["process_source"] != "ThpRuntime::current":
        fail(f"{pid_label}: config.process_source mismatch")
    expected = _expected_tuple(expected_min, expected_knob)
    for field in ("requested", "resolved", "process"):
        obj = cfg[field]
        _keys_exact(obj, TUPLE_KEYS, f"{pid_label}: config.{field}")
        if obj != expected:
            fail(f"{pid_label}: config.{field} disagrees with expected tuple")
    for key in ("config_conflicts_delta", "tuple_conflicts_delta"):
        if not _is_int(cfg[key]) or cfg[key] != 0:
            fail(f"{pid_label}: config.{key} must be integer 0")


def _check_path_oracle(rec, arm, scenario, pid_label):
    po = rec["path_oracle"]
    _keys_exact(po, PATH_KEYS, f"{pid_label}: path_oracle")
    root_attempts = rec["realloc_advice_attempts"]
    root_applicable = rec["realloc_advice_applicable"]
    if arm == "mi":
        if po["observer_name"] is not None or po["observer_present"] is not False \
                or po["observer_count"] is not None or po["advice_applicable"] is not False:
            fail(f"{pid_label}: mi path_oracle must be all null/false")
        if root_attempts is not None or root_applicable is not False:
            fail(f"{pid_label}: mi root advice fields must be null/false")
        return
    if po["observer_name"] != OBSERVER_NAME:
        fail(f"{pid_label}: observer_name mismatch")
    if po["observer_present"] is not True:
        fail(f"{pid_label}: observer_present must be true (bench-internals build)")
    count = po["observer_count"]
    if not _is_int(count) or count < 0:
        fail(f"{pid_label}: observer_count must be a nonnegative integer, got {count!r}")
    expected_applicable = arm in KNOB_ARMS
    if po["advice_applicable"] is not expected_applicable:
        fail(f"{pid_label}: advice_applicable must be {expected_applicable}")
    if root_attempts != count or root_applicable is not expected_applicable:
        fail(f"{pid_label}: root advice fields disagree with path_oracle")
    if arm in KNOB_ARMS:
        expected = JOB_REPEAT[scenario]
        if count != expected:
            fail(
                f"{pid_label}: O2 activation oracle failed for {arm} on {scenario}: "
                f"expected {expected} fresh-advice attempts, got {count}"
            )


def _check_counters(rec, arm, scenario, pid_label):
    counters = rec["realloc_counters"]
    _keys_exact(counters, COUNTER_OBJ_KEYS, f"{pid_label}: realloc_counters")
    if counters["scope"] != SCOPE:
        fail(f"{pid_label}: realloc_counters.scope mismatch")
    if arm == "mi":
        for key in COUNTER_KEYS:
            if counters[key] is not None:
                fail(f"{pid_label}: mi realloc_counters.{key} must be null")
        if counters["instrumentation"] != MI_INSTRUMENTATION:
            fail(f"{pid_label}: mi instrumentation mismatch")
        return
    for key in COUNTER_KEYS:
        val = counters[key]
        if not _is_int(val) or val < 0:
            fail(f"{pid_label}: realloc_counters.{key} must be a nonnegative integer, got {val!r}")
    if counters["instrumentation"] != SEFER_INSTRUMENTATION:
        fail(f"{pid_label}: instrumentation mismatch")
    expected_calls = n_steps(scenario)
    expected_large = n_large_steps(scenario)
    if counters["realloc_calls"] != expected_calls:
        fail(
            f"{pid_label}: O3 census: realloc_calls {counters['realloc_calls']} != "
            f"derived {expected_calls} for {scenario}"
        )
    grew_large = counters["realloc_inplace"] + counters["realloc_move_dest_large_realloc_move"]
    if grew_large != expected_large:
        fail(
            f"{pid_label}: O3 census: inplace + move_dest_large_realloc_move "
            f"{grew_large} != derived Large-step count {expected_large}"
        )
    moved = (
        counters["realloc_move_dest_small"]
        + counters["realloc_move_dest_large_realloc_move"]
        + counters["realloc_move_dest_large_alloc"]
    )
    if moved != counters["realloc_calls"] - counters["realloc_inplace"]:
        fail(f"{pid_label}: O3 census: move destination identity mismatch")


def _validate_record(rec, scenario, reps, seen, pids):
    if not isinstance(rec, dict):
        fail("record is not a JSON object")
    _keys_exact(rec, TOP_KEYS, "record")
    if rec["schema"] != SCHEMA or rec["schema_version"] != SCHEMA_VERSION:
        fail(
            f"record schema mismatch: {rec['schema']!r} v{rec['schema_version']!r} "
            f"(P617 requires {SCHEMA!r} v{SCHEMA_VERSION}; v1 schemas are rejected)"
        )
    if rec["entrypoint"] != ENTRYPOINT:
        fail(f"record entrypoint must be {ENTRYPOINT!r}")
    if "rep" not in rec:
        fail("record missing injected rep field")
    rep = rec["rep"]
    if not _is_int(rep) or not 1 <= rep <= reps:
        fail(f"bad rep field: {rep!r}")
    arm = rec["arm"]
    if arm not in ARMS:
        fail(f"bad arm field: {arm!r}")
    if rec["scenario"] != scenario:
        fail(f"rep={rep} arm={arm}: scenario {rec['scenario']!r} != {scenario!r}")
    expected_binary, expected_allocator = ARM_META[scenario][arm]
    if rec["binary"] != expected_binary or rec["global_allocator"] != expected_allocator:
        fail(f"rep={rep} arm={arm}: binary/allocator identity disagrees with arm (permuted arm?)")
    key = (rep, arm)
    if key in seen:
        fail(f"duplicate record rep={rep} arm={arm}")
    seed = rec["seed"]
    if not _is_int(seed) or seed <= 0:
        fail(f"rep={rep} arm={arm}: seed must be a positive integer")
    if seed != rep * 7 + 3:
        fail(f"rep={rep} arm={arm}: seed must equal rep * 7 + 3, got {seed}")
    if not _is_finite_num(rec["scale"]) or rec["scale"] != 1.0:
        fail(f"rep={rep} arm={arm}: scale must be 1.0")
    ops = rec["ops"]
    if not _is_int(ops) or ops != JOB_OPS[scenario]:
        fail(f"rep={rep} arm={arm}: ops must be {JOB_OPS[scenario]}, got {ops!r}")
    wall_ns = rec["wall_ns"]
    ns_per_op = rec["ns_per_op"]
    if not _is_int(wall_ns) or wall_ns <= 0:
        fail(f"rep={rep} arm={arm}: wall_ns must be a positive integer")
    if not _is_finite_num(ns_per_op) or ns_per_op <= 0:
        fail(f"rep={rep} arm={arm}: ns_per_op must be finite positive")
    implied = wall_ns / ops
    if abs(ns_per_op - implied) > max(0.01, 0.001 * implied):
        fail(f"rep={rep} arm={arm}: ns_per_op disagrees with wall_ns/ops")
    if not _is_int(rec["peak_rss"]) or rec["peak_rss"] <= 0:
        fail(f"rep={rep} arm={arm}: peak_rss must be a positive integer")
    for field in ("end_rss", "checksum"):
        if not _is_int(rec[field]) or rec[field] < 0:
            fail(f"rep={rep} arm={arm}: {field} must be a nonnegative integer")
    pid_label = f"rep={rep} arm={arm}"
    process = rec["process"]
    _keys_exact(process, PROCESS_KEYS, f"{pid_label}: process")
    pid = process["pid"]
    if not _is_int(pid) or pid <= 0:
        fail(f"{pid_label}: process.pid must be a positive integer")
    if pid in pids:
        fail(f"{pid_label}: duplicate process.pid {pid} (arms must be process-isolated)")
    pids.add(pid)
    if not isinstance(process["os"], str) or not process["os"]:
        fail(f"{pid_label}: process.os must be a non-empty string")
    if process["isolation"] != "one_arm_per_process":
        fail(f"{pid_label}: process.isolation mismatch")
    if process["binary"] != expected_binary or process["global_allocator"] != expected_allocator:
        fail(f"{pid_label}: process identity disagrees with arm (permuted arm?)")
    _check_window(rec, arm, scenario, pid_label)
    _check_split_fields(rec, pid_label)
    _check_config(rec, arm, pid_label)
    _check_path_oracle(rec, arm, scenario, pid_label)
    _check_counters(rec, arm, scenario, pid_label)
    seen[key] = rec


def validate_records(records, scenario, kind, reps):
    if kind != "timing":
        fail(f"unknown kind {kind!r}: the P617 slot runs only timing jobs")
    if scenario not in TIMING_SCENARIOS:
        fail(f"scenario {scenario!r} is not valid for kind timing")
    if not _is_int(reps) or reps < 1:
        fail(f"reps must be a positive integer, got {reps!r}")
    expected_total = reps * len(ARMS)
    if len(records) != expected_total:
        fail(f"truncated/series size mismatch: expected {expected_total} records, got {len(records)}")
    seen = {}
    pids = set()
    for rec in records:
        _validate_record(rec, scenario, reps, seen, pids)
    for rep in range(1, reps + 1):
        for arm in ARMS:
            if (rep, arm) not in seen:
                fail(f"missing record rep={rep} arm={arm}")
        base = seen[(rep, "sefer")]
        for arm in ARMS:
            rec = seen[(rep, arm)]
            if rec["seed"] != base["seed"] or rec["ops"] != base["ops"] \
                    or rec["checksum"] != base["checksum"]:
                fail(f"rep={rep}: seed/ops/checksum mismatch between sefer and {arm}")


def load_raw(path):
    records = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if line.strip():
                rec = strict_json_loads(line, f"{path}:{lineno}")
                if not isinstance(rec, dict):
                    fail(f"{path}:{lineno}: record is not a JSON object")
                records.append(rec)
    return records


def validate_file(path, scenario, kind, reps):
    validate_records(load_raw(path), scenario, kind, reps)
    print(
        f"p617 validation ok: {int(reps) * len(ARMS)} records, kind={kind} "
        f"scenario={scenario} schema={SCHEMA} v{SCHEMA_VERSION}"
    )


# ------------------------------------------------------------ collect (raw)
def collect(scenario, out_dir, reps=REPS):
    """Fail-closed collection: P610 parse_raw contract per raw .stdout file,
    status files, and the block-local order.txt journal."""
    if scenario not in TIMING_SCENARIOS:
        fail(f"collect: invalid scenario {scenario!r}")
    if not _is_int(reps) or reps < 1:
        fail("collect: reps must be a positive integer")
    out = Path(out_dir)
    host_path = out / "host.txt"
    if not host_path.is_file():
        fail(f"collect: missing {host_path}")
    host = host_path.read_text(encoding="utf-8").strip()
    if not host:
        fail("collect: empty host identity")
    order_path = out / "order.txt"
    if not order_path.is_file():
        fail(f"collect: missing {order_path}")
    order_lines = [line for line in order_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    parsed = []
    for line in order_lines:
        fields = line.split("\t")
        if len(fields) != 4:
            fail(f"collect: malformed order.txt line {line!r}")
        series, rep_s, pos_s, label = fields
        if series != "timing":
            fail(f"collect: unknown order.txt series {series!r}")
        if not rep_s.isdigit() or not pos_s.isdigit():
            fail(f"collect: non-numeric rep/position in {line!r}")
        parsed.append((int(rep_s), int(pos_s), label))
    want_block = expected_block(scenario, reps)
    if parsed != want_block:
        fail("collect: order.txt block journal does not match the frozen 5-arm rotation")
    wanted_stdout = set()
    wanted_status = set()
    for rep, _pos, label in want_block:
        base = f"timing_{scenario}_{label}_rep{rep}"
        wanted_stdout.add(base + ".stdout")
        wanted_status.add(base + ".status")
    found_stdout = {n for n in os.listdir(out) if n.startswith("timing_") and n.endswith(".stdout")}
    found_status = {n for n in os.listdir(out) if n.startswith("timing_") and n.endswith(".status")}
    if found_stdout != wanted_stdout:
        fail(
            f"collect: stdout file set mismatch; missing={sorted(wanted_stdout - found_stdout)} "
            f"extra={sorted(found_stdout - wanted_stdout)}"
        )
    if found_status != wanted_status:
        fail(
            f"collect: status file set mismatch; missing={sorted(wanted_status - found_status)} "
            f"extra={sorted(found_status - wanted_status)}"
        )
    rows = []
    for rep, _pos, label in want_block:
        base = out / f"timing_{scenario}_{label}_rep{rep}"
        status_lines = [
            l for l in base.with_suffix(".status").read_text(encoding="utf-8").splitlines() if l.strip()
        ]
        if len(status_lines) != 1 or len(status_lines[0].split()) != 1:
            fail(f"collect: malformed status file {base}.status")
        try:
            rc = int(status_lines[0].strip(), 10)
        except ValueError:
            fail(f"collect: status is not an integer in {base}.status")
        if rc != 0:
            fail(f"collect: nonzero return code {rc} in {base}.status")
        text = base.with_suffix(".stdout").read_text(encoding="utf-8")
        try:
            obj = p610.parse_raw(text)
        except Exception as exc:  # noqa: BLE001
            fail(f"collect: {base}.stdout failed p610.parse_raw: {exc}")
        if not isinstance(obj, dict):
            fail(f"collect: {base}.stdout JSON record is not an object")
        if obj.get("scenario") != scenario:
            fail(f"collect: {base}.stdout scenario mismatch")
        if obj.get("arm") != label:
            fail(f"collect: {base}.stdout arm {obj.get('arm')!r} != label {label!r}")
        obj["rep"] = rep
        rows.append(obj)
    raw_path = out / "raw.jsonl"
    with open(raw_path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n")
    print(f"p617 collect ok: {len(rows)} records -> {raw_path} (host={host})")


# ---------------------------------------------------------------- statistics
def _median_fraction(values):
    vals = sorted(Fraction(v) for v in values)
    n = len(vals)
    if n % 2 == 1:
        return vals[n // 2]
    return (vals[n // 2 - 1] + vals[n // 2]) / 2


class _SplitMix64:
    MASK = (1 << 64) - 1

    def __init__(self, seed):
        self.state = seed & self.MASK

    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & self.MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self.MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self.MASK
        return z ^ (z >> 31)

    def below(self, n):
        return self.next() % n


def _quantile(sorted_vals, q):
    n = len(sorted_vals)
    if n == 0:
        fail("quantile of empty list")
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def _stime_ticks(rec, label):
    km = rec["kernel_ms"]
    if not _is_int(km) or km < 0 or km % TICK_MS != 0:
        fail(f"{label}: kernel_ms must be a multiple of {TICK_MS}")
    return km // TICK_MS


def split_share_pairs(by, reps):
    pairs = []
    for rep in range(1, reps + 1):
        h = by[(rep, "sefer_hpbmin1")]
        m = by[(rep, "mi")]
        wt = h["wall_ns"] - m["wall_ns"]
        kt = _stime_ticks(h, f"rep={rep} sefer_hpbmin1") - _stime_ticks(m, f"rep={rep} mi")
        pairs.append((wt, kt))
    return pairs


def split_share_ci(pairs):
    """S = TICK_NS * sum(d_stime_ticks) / sum(d_wall_ns) with deterministic
    paired bootstrap (BOOTSTRAP_RESAMPLES draws, seed BOOTSTRAP_SEED)."""
    total_wt = sum(wt for wt, _ in pairs)
    total_kt = sum(kt for _, kt in pairs)
    if total_wt <= 0:
        return None, None, None, False, "nonpositive wall-residual sum"
    point = TICK_NS * total_kt / total_wt
    rng = _SplitMix64(BOOTSTRAP_SEED)
    n = len(pairs)
    vals = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sw = 0
        sk = 0
        for _ in range(n):
            wt, kt = pairs[rng.below(n)]
            sw += wt
            sk += kt
        if sw <= 0:
            return point, None, None, False, "degenerate bootstrap resample"
        vals.append(TICK_NS * sk / sw)
    vals.sort()
    return point, _quantile(vals, 0.025), _quantile(vals, 0.975), True, ""


def control_anchor(by, reps):
    point, lo, hi = ratio_ci(by, reps, "sefer_control", "sefer", tcrit_975(reps - 1))
    ok = lo >= CONTROL_WINDOW[0] and hi <= CONTROL_WINDOW[1]
    return point, lo, hi, ok


def adequacy_gate(by_r, reps, split):
    point, lo, hi, ok, why = split
    wall_medians = {
        arm: statistics.median(by_r[(rep, arm)]["wall_ns"] for rep in range(1, reps + 1))
        for arm in ARMS
    }
    min_wall = min(wall_medians.values())
    wall_ok = min_wall >= ADEQUACY_MIN_WALL_NS
    width = (hi - lo) if (ok and hi is not None) else None
    width_ok = width is not None and width <= ADEQUACY_MAX_CI_WIDTH
    return wall_ok, width_ok, wall_medians, width, why


def regime_shape_gate(by_w, by_r, reps):
    counters = (
        "realloc_inplace",
        "realloc_move_dest_large_realloc_move",
        "realloc_move_dest_small",
    )
    for arm in SEFER_ARMS:
        for key in counters:
            w_vals = [by_w[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
            r_vals = [by_r[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
            w_med = _median_fraction(w_vals)
            r_med = _median_fraction(r_vals) / REPEAT_CHAINS
            if w_med != r_med:
                return False, f"{arm}.{key}: run R per-chain median {r_med} != run W median {w_med}"
    return True, ""


def d_triggers(by_w, reps):
    tcrit = tcrit_975(reps - 1)
    _, _, hs_hi = ratio_ci(by_w, reps, "sefer_hpbmin1", "sefer", tcrit)
    _, _, hm_hi = ratio_ci(by_w, reps, "sefer_hpbmin1", "mi", tcrit)
    _, _, sm_hi = ratio_ci(by_w, reps, "sefer", "mi", tcrit)
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by_w, reps)
    triggers = {
        "(i) sefer_hpbmin1/sefer upper > 0.90": hs_hi > WIN_UPPER,
        "(ii) sefer_hpbmin1/mi upper <= 1.10": hm_hi <= GAP_UPPER,
        "(iii) sefer/mi upper <= 1.10": sm_hi <= GAP_UPPER,
        "(iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]": not ctrl_ok,
    }
    return triggers, {
        "hs_hi": hs_hi, "hm_hi": hm_hi, "sm_hi": sm_hi,
        "ctrl_point": ctrl_point, "ctrl_lo": ctrl_lo, "ctrl_hi": ctrl_hi,
    }


# -------------------------------------------------------------- reduce output
def _median_field(by, reps, arm, field):
    vals = [by[(rep, arm)][field] for rep in range(1, reps + 1)]
    if any(v is None for v in vals):
        return None
    return statistics.median(vals)


def _oracle_summary(by, scenario, reps):
    n = reps * len(ARMS)
    sefer_n = reps * len(SEFER_ARMS)
    knob_n = reps * len(KNOB_ARMS)
    budget = JOB_BUDGET[scenario]
    repeat = JOB_REPEAT[scenario]
    lines = [
        f"- grid: {n} records = {reps} paired reps x {len(ARMS)} arms; per-rep seed == rep*7+3; "
        "fresh process per (rep, arm); same-rep ops/checksum pairing",
        f"- O1 config (R26-4): requested == resolved == process tuple and zero conflict deltas in "
        f"{sefer_n}/{sefer_n} Sefer records; window.cache_budget_bytes == {budget} in "
        f"{sefer_n}/{sefer_n} Sefer records, null in {reps}/{reps} mi records",
        f"- O2 activation: knob arms ({', '.join(KNOB_ARMS)}) fresh-advice == {repeat} per record in "
        f"{knob_n}/{knob_n} records; plain arms recorded (no asserted value)",
        f"- O3 census (derived from chain_sizes): realloc_calls == {n_steps(scenario)}; "
        f"inplace + move_dest_large_realloc_move == {n_large_steps(scenario)} in "
        f"{sefer_n}/{sefer_n} Sefer records",
        f"- O4 v2 fields: schema {SCHEMA!r} v{SCHEMA_VERSION}, window.mode={JOB_MODE[scenario]!r}, "
        f"repeat_chains={repeat}, faults/user_ms/kernel_ms/tick_ms=10/CPU ns verified in {n}/{n} records",
    ]
    return lines


def _ratio_table(by, reps):
    tcrit = tcrit_975(reps - 1)
    lines = [
        "| ratio | role | point [95% interval] |",
        "|---|---|---:|",
    ]
    table = {}
    for num, den, role in EXPECTED_RATIO_PAIRS:
        point, lo, hi = ratio_ci(by, reps, num, den, tcrit)
        table[f"{num}/{den}"] = (point, lo, hi)
        lines.append(f"| {num}/{den} | {role} | {point:.4f} [{lo:.4f}; {hi:.4f}] |")
    return lines, table


def _fault_cpu_table(by, reps, scenario):
    repeat = JOB_REPEAT[scenario]
    per_chain = scenario == SCENARIO_R
    unit = "per chain (total/512)" if per_chain else "per rep"
    lines = [
        f"| arm | median faults_minor ({unit}) | median faults_major | median user_ms | "
        "median kernel_ms | median thread_cpu_ns | median process_cpu_ns | median anon_huge_pages_kib |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        def med(field):
            raw = _median_field(by, reps, arm, field)
            if raw is None:
                return "n/a"
            if per_chain and field in ("faults_minor", "faults_major"):
                return f"{raw / repeat:.1f}"
            if isinstance(raw, float):
                return f"{raw:.1f}"
            return f"{raw}"
        lines.append(
            f"| {arm} | {med('faults_minor')} | {med('faults_major')} | {med('user_ms')} | "
            f"{med('kernel_ms')} | {med('thread_cpu_ns')} | {med('process_cpu_ns')} | "
            f"{med('anon_huge_pages_kib')} |"
        )
    return lines


def _composition_table(by, reps, scenario):
    repeat = JOB_REPEAT[scenario]
    per_chain = scenario == SCENARIO_R
    unit = f"per chain (total/{repeat})" if per_chain else "per rep"
    lines = [
        f"| arm | median faults_minor ({unit}) | median fresh-advice attempts ({unit}) | "
        f"median inplace ({unit}) | median move_dest_large_realloc_move ({unit}) | "
        f"median move_dest_small ({unit}) |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def med_counter(arm, key):
        vals = [by[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
        if any(v is None for v in vals):
            return "n/a"
        m = _median_fraction(vals)
        if per_chain:
            m = m / repeat
        return f"{float(m):.1f}"

    for arm in ARMS:
        faults = _median_field(by, reps, arm, "faults_minor")
        faults_s = "n/a" if faults is None else (
            f"{faults / repeat:.1f}" if per_chain else f"{faults:.1f}"
        )
        if arm == "mi":
            attempts_s = "null (no Sefer observer)"
        else:
            vals = [by[(rep, arm)]["path_oracle"]["observer_count"] for rep in range(1, reps + 1)]
            m = _median_fraction(vals)
            if per_chain:
                m = m / repeat
            attempts_s = f"{float(m):.1f}"
        lines.append(
            f"| {arm} | {faults_s} | {attempts_s} | "
            f"{med_counter(arm, 'realloc_inplace')} | "
            f"{med_counter(arm, 'realloc_move_dest_large_realloc_move')} | "
            f"{med_counter(arm, 'realloc_move_dest_small')} |"
        )
    return lines


def _job_section(by, reps, scenario, include_p609_ref=False):
    lines = [
        f"### Job {'W' if scenario == SCENARIO_W else 'R'} — scenario `{scenario}`",
        "",
        "Oracles (enforced fail-closed by validate):",
        *_oracle_summary(by, scenario, reps),
        "",
        "Paired time ratios (geometric mean of per-rep log ratios, Student-t 95% "
        f"interval, df = {reps - 1}):",
        "",
    ]
    ratio_lines, ratio_table = _ratio_table(by, reps)
    lines += ratio_lines
    if include_p609_ref:
        lines.append("")
        lines.append("P609 archived reference (control of reproducibility, NOT a repeat claim):")
        for name, ref in P609_REFERENCE.items():
            point, lo, hi = ratio_table[name]
            lines.append(
                f"- {name}: in-run {point:.4f} [{lo:.4f}; {hi:.4f}] vs P609 "
                f"{ref[0]:.4f} [{ref[1]:.4f}; {ref[2]:.4f}]"
            )
    lines += [
        "",
        f"Fault/CPU tables (mechanism evidence, NOT time evidence; {scenario}; "
        "user_ms/kernel_ms are 10 ms tick-quantized and used for the split ONLY in Job R; "
        "Job W values are reported as quantized and excluded):",
        "",
        *_fault_cpu_table(by, reps, scenario),
        "",
        f"Per-chain fault/advice composition ({'per chain total/512' if scenario == SCENARIO_R else 'per rep'}):",
        "",
        *_composition_table(by, reps, scenario),
    ]
    return lines, ratio_table


def reduce_both(warm_records, repeat_records, reps):
    validate_records(warm_records, SCENARIO_W, "timing", reps)
    validate_records(repeat_records, SCENARIO_R, "timing", reps)
    by_w = {(r["rep"], r["arm"]): r for r in warm_records}
    by_r = {(r["rep"], r["arm"]): r for r in repeat_records}
    lines = [
        "# P617 job summary: realloc x2 warm kernel/fault split (Job W + Job R)",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc` only. "
        "Jobs are separate one-host jobs and are NEVER pooled; every ratio is "
        "within its own job; absolute times are never compared across jobs.",
        "",
    ]
    w_lines, _ = _job_section(by_w, reps, SCENARIO_W, include_p609_ref=True)
    lines += w_lines
    triggers, _vals = d_triggers(by_w, reps)
    lines += [
        "",
        "Job W D trigger evaluation (frozen; D is evaluated FIRST and suppresses X/Y/Z'):",
    ]
    for name, fired in triggers.items():
        lines.append(f"- {name}: {'FIRES' if fired else 'no'}")
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by_w, reps)
    lines.append(
        f"- Job W control anchor: {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] in "
        f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if ctrl_ok else 'FAIL'}"
    )
    d_fires = any(triggers.values())

    lines.append("")
    r_lines, r_ratios = _job_section(by_r, reps, SCENARIO_R, include_p609_ref=False)
    lines += r_lines

    r_ctrl_point, r_ctrl_lo, r_ctrl_hi, r_ctrl_ok = control_anchor(by_r, reps)
    pairs = split_share_pairs(by_r, reps)
    split = split_share_ci(pairs)
    point, lo, hi, s_ok, s_why = split
    wall_ok, width_ok, wall_meds, width, _why = adequacy_gate(by_r, reps, split)
    shape_ok, shape_why = regime_shape_gate(by_w, by_r, reps)
    hm_point, hm_lo, hm_hi = r_ratios["sefer_hpbmin1/mi"]
    residual_ok = hm_hi > GAP_UPPER

    lines.extend([
        "",
        "Job R split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the paired "
        "reps (`sefer_hpbmin1 - mi`), deterministic paired bootstrap "
        f"{BOOTSTRAP_RESAMPLES} resamples, splitmix64 seed {BOOTSTRAP_SEED}:",
        f"- split S point: {point:.4f}" if point is not None else f"- split S: not computable ({s_why})",
        f"- split S 95% bootstrap interval: [{lo:.4f}; {hi:.4f}]" if s_ok
        else f"- split S interval: not computed ({s_why})",
        f"- adequacy gate: wall medians min {min(wall_meds.values()) / 1e6:.1f} ms >= 100 ms: "
        f"{'PASS' if wall_ok else 'FAIL'}; bootstrap CI width "
        f"{'n/a' if width is None else f'{width:.4f}'} <= {ADEQUACY_MAX_CI_WIDTH}: "
        f"{'PASS' if width_ok else 'FAIL'}",
        "- adequacy per-arm median wall_ns: " + ", ".join(
            f"{arm}={wall_meds[arm] / 1e6:.1f}ms" for arm in ARMS
        ),
        f"- Job R control anchor: {r_ctrl_point:.4f} [{r_ctrl_lo:.4f}; {r_ctrl_hi:.4f}] in "
        f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if r_ctrl_ok else 'FAIL'}",
        f"- regime-SHAPE gate (Job R per-chain medians == Job W per-rep medians for every Sefer arm): "
        f"{'PASS' if shape_ok else 'FAIL: ' + shape_why}",
        f"- repeated-window residual reproduction sefer_hpbmin1/mi upper {hm_hi:.4f} > {GAP_UPPER}: "
        f"{'PASS' if residual_ok else 'FAIL'} (interval [{hm_lo:.4f}; {hm_hi:.4f}])",
    ])

    if d_fires:
        lines.append("")
        lines.append(
            "OUTCOME: D — in-run contradiction with P609 recorded; all in-run Job W/Job R "
            "tables are printed; no X/Y/Z' letter is issued on top of D; the owner re-scopes "
            "before any next slot."
        )
        return "\n".join(lines) + "\n"

    prereq_failures = []
    if not r_ctrl_ok:
        prereq_failures.append("Job R control anchor outside [0.98, 1.02] (after allowed repeats)")
    if not wall_ok:
        prereq_failures.append("adequacy: median repeated-window wall < 100 ms for at least one arm")
    if not width_ok:
        prereq_failures.append("adequacy: bootstrap CI width > 0.20 or not computable")
    if not shape_ok:
        prereq_failures.append(f"regime-SHAPE gate failed: {shape_why}")
    if not residual_ok:
        prereq_failures.append("repeated-window sefer_hpbmin1/mi residual not reproduced (upper <= 1.10)")

    lines.append("")
    if prereq_failures:
        lines.append("OUTCOME: Z' — split still not computable; failed prerequisites: "
                     + "; ".join(prereq_failures))
        return "\n".join(lines) + "\n"
    if s_ok and lo >= KERNEL_SHARE_HALF:
        lines.append(
            f"OUTCOME: X — kernel/fault path dominates (S lower bound {lo:.4f} >= {KERNEL_SHARE_HALF}); "
            "verdict scoped to the repeated regime; next step a SEPARATE preregistered slot/design "
            "(P618) with candidate flags or existing handles; NO default change authorized."
        )
    elif s_ok and hi < KERNEL_SHARE_HALF:
        lines.append(
            f"OUTCOME: Y — user-space code dominates (S upper bound {hi:.4f} < {KERNEL_SHARE_HALF}); "
            "verdict scoped to the repeated regime; next step a different lever class, separate design; "
            "NO default change authorized."
        )
    else:
        lines.append(
            "OUTCOME: Z' — the split is still not computable (bootstrap interval covers 0.50); "
            "exact faults/total-CPU tables are mechanism evidence; hand the options to the owner "
            "(accept faults without a kernel-time split, or authorize per-syscall instrumentation); "
            "NO flag is ordered."
        )
    return "\n".join(lines) + "\n"


def reduce_single(records, scenario, reps):
    validate_records(records, scenario, "timing", reps)
    by = {(r["rep"], r["arm"]): r for r in records}
    lines = [
        f"# P617 job summary: scenario `{scenario}` ({reps} paired reps x 5 arms)",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc` only. "
        "Ratios within this one job only; hosts and jobs are never pooled.",
        "",
    ]
    section, ratio_table = _job_section(by, reps, scenario, include_p609_ref=(scenario == SCENARIO_W))
    lines += section
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by, reps)
    lines += [
        "",
        f"Control anchor sefer_control/sefer: {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] "
        f"in [{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if ctrl_ok else 'FAIL'}",
    ]
    if not ctrl_ok:
        lines.append(
            "SS8(a): re-dispatch THIS SAME slot definition up to two additional repeats "
            "(same commit, same arm list) before any verdict is written; if the control still "
            "fails, report UNKNOWN."
        )
    if scenario == SCENARIO_W:
        triggers, _vals = d_triggers(by, reps)
        lines.append("")
        lines.append("Job W D trigger evaluation (frozen; D is evaluated FIRST and suppresses X/Y/Z'):")
        for name, fired in triggers.items():
            lines.append(f"- {name}: {'FIRES' if fired else 'no'}")
        lines.append(
            "Job W D: "
            + ("FIRES — in-run contradiction with P609; no X/Y/Z' letter is issued; owner re-scopes."
               if any(triggers.values())
               else "does not fire")
        )
        lines.append("Split S and X/Y/Z' require the Job R artifact (use `reduce --both`).")
    else:
        pairs = split_share_pairs(by, reps)
        split = split_share_ci(pairs)
        point, lo, hi, s_ok, s_why = split
        wall_ok, width_ok, wall_meds, width, _why = adequacy_gate(by, reps, split)
        _, _, hm_hi = ratio_table["sefer_hpbmin1/mi"]
        residual_ok = hm_hi > GAP_UPPER
        lines += [
            "",
            "Job R split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the paired reps "
            f"(`sefer_hpbmin1 - mi`), deterministic paired bootstrap {BOOTSTRAP_RESAMPLES} "
            f"resamples, splitmix64 seed {BOOTSTRAP_SEED}:",
            f"- split S point: {point:.4f}" if point is not None else f"- split S: not computable ({s_why})",
            f"- split S 95% bootstrap interval: [{lo:.4f}; {hi:.4f}]" if s_ok
            else f"- split S interval: not computed ({s_why})",
            f"- adequacy gate: min arm median wall {min(wall_meds.values()) / 1e6:.1f} ms >= 100 ms: "
            f"{'PASS' if wall_ok else 'FAIL'}; CI width "
            f"{'n/a' if width is None else f'{width:.4f}'} <= {ADEQUACY_MAX_CI_WIDTH}: "
            f"{'PASS' if width_ok else 'FAIL'}",
            f"- repeated-window residual reproduction sefer_hpbmin1/mi upper {hm_hi:.4f} > {GAP_UPPER}: "
            f"{'PASS' if residual_ok else 'FAIL'}",
            "- regime-SHAPE gate: deferred (requires Job W raw via `reduce --both`)",
            "- D-first suppression: requires Job W raw via `reduce --both`",
        ]
        tentative = "Z'"
        if ctrl_ok and wall_ok and width_ok and residual_ok and s_ok:
            if lo >= KERNEL_SHARE_HALF:
                tentative = "X"
            elif hi < KERNEL_SHARE_HALF:
                tentative = "Y"
        lines.append(f"tentative letter (subject to Job W D and regime-SHAPE gates): {tentative}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------ post-dispatch identity
def identity(dir_path, scenario):
    if scenario not in TIMING_SCENARIOS:
        fail(f"identity oracle: invalid scenario {scenario!r}")
    d = Path(dir_path)
    bin_sha = d / "bin.sha256"
    machine = d / "machine.txt"
    for path in (bin_sha, machine):
        if not path.is_file():
            fail(f"identity oracle: missing {path}")
    entries = {}
    for line in bin_sha.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 2:
            fail(f"identity oracle: malformed bin.sha256 line {line!r}")
        digest, raw_name = parts
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            fail(f"identity oracle: malformed sha256 digest for {raw_name!r}")
        name = raw_name.replace("\\", "/").rsplit("/", 1)[-1]
        if not name or name in (".", ".."):
            fail(f"identity oracle: empty binary name in line {line!r}")
        if name in entries:
            fail(f"identity oracle: duplicate sha256 entry for {name!r}")
        entries[name] = digest
    expected_names = {"sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc"}
    if set(entries) != expected_names:
        fail(
            f"identity oracle: bin.sha256 must list exactly {sorted(expected_names)}, "
            f"got {sorted(entries)}"
        )
    if len(set(entries.values())) != len(entries):
        fail("identity oracle: two binaries share one sha256 digest")
    text = machine.read_text(encoding="utf-8")
    lines = text.splitlines()
    for token in (
        "features: production internals bench-internals",
        "git HEAD: ",
        "Cargo.lock SHA-256: ",
        "THP enabled: ",
        "THP defrag: ",
        "scenario: ",
    ):
        if not any(line.startswith(token) for line in lines):
            fail(f"identity oracle: machine.txt is missing a '{token}' line")
    scenario_line = next(line for line in lines if line.startswith("scenario: "))
    if scenario_line.split(":", 1)[1].strip() != scenario:
        fail(f"identity oracle: machine.txt scenario mismatch (expected {scenario})")
    print(f"p617 identity ok: {sorted(entries)} scenario={scenario}")


# --------------------------------------------------- slot yml contract check
def check_slot_yml_contract(slot_path=None):
    path = Path(slot_path) if slot_path else _HERE / "p617_slot.yml"
    text = path.read_text(encoding="utf-8")
    if "\r" in text:
        fail("slot yml contract: CR bytes in p617_slot.yml")
    required = [
        "workflow_dispatch:",
        "runner:",
        "seed:",
        "realloc_x2_warm",
        "realloc_x2_warm_repeat",
        "REPS: 80",
        "rep * 7 + 3",
        "p617_global_allocator_sefer",
        "p617_global_allocator_sefer_rmmin1",
        "p617_global_allocator_sefer_hpbmin1",
        "p617_global_allocator_mimalloc",
        "p617_global_allocator_sefer_b4m",
        "p617_global_allocator_sefer_rmmin1_b4m",
        "p617_global_allocator_sefer_hpbmin1_b4m",
        "production internals bench-internals",
        "p617_slot_tools.py collect",
        "p617_slot_tools.py validate",
        "p617_slot_tools.py reduce",
        "p617_slot_tools.py identity",
        "p617_slot_tools.py --selftest",
    ]
    for token in required:
        if token not in text:
            fail(f"slot contract: {path.name} is missing {token!r}")
    if "pull_request" in text or "push:" in text:
        fail("slot contract: only manual workflow_dispatch is allowed (docs-tree only)")
    if ".github/" in "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#")):
        fail("slot contract: must not reference .github/ paths")


# ---------------------------------------------- synthetic record construction
FIXTURE_REPS = 12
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


def kt_const(k):
    return lambda rep: k


def kt_cover(rep):
    return 6 if rep % 4 == 0 else 5


def kt_near_x(rep):
    return 7 if rep % 4 == 0 else 6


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
    ns_mult = dict(ns_mult or {})
    if control_fail:
        ns_mult["sefer_control"] = ns_mult.get("sefer_control", 1.0) * 1.05
    if coarse:
        for arm in ARMS:
            ns_mult[arm] = ns_mult.get(arm, 1.0) * 0.05
    kt_fn = kt_fn or kt_const(8)
    repeat = JOB_REPEAT[scenario]
    mode = JOB_MODE[scenario]
    budget = JOB_BUDGET[scenario]
    ops = JOB_OPS[scenario]
    pid = pid_base
    records = []
    schema_bad_done = False
    fault_bad_done = False
    for rep in range(1, reps + 1):
        seed = rep * 7 + 3
        checksum = 900_000 + rep
        variation = 1.0 + 0.001 * ((rep % 5) - 2)
        for arm in ARMS:
            pid += 1
            binary, allocator = ARM_META[scenario][arm]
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
            sizes, _ = p609.chain_steps(*p609.SCENARIO_CHAIN[BASE_SCENARIO])
            move_bytes = (sum(sizes) + 11 * 64) * repeat
            if arm == "mi":
                config = {key: None for key in CONFIG_KEYS}
                config["applicable"] = False
                path_oracle = {
                    "observer_name": None,
                    "observer_present": False,
                    "observer_count": None,
                    "advice_applicable": False,
                }
                counters = {key: None for key in COUNTER_KEYS}
                counters["scope"] = SCOPE
                counters["instrumentation"] = MI_INSTRUMENTATION
                advice_attempts = None
                advice_applicable = False
            else:
                expected_min, knob_val = ARM_TUPLE[arm]
                expected_tuple = _expected_tuple(expected_min, knob_val)
                config = {
                    "applicable": True,
                    "knob": ARM_KNOB[arm],
                    "requested_realloc_min_bytes": knob_val,
                    "requested_min_bytes": expected_min,
                    "configured_at": CONFIGURED_AT,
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
                    "observer_name": OBSERVER_NAME,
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
                    "scope": SCOPE,
                    "instrumentation": SEFER_INSTRUMENTATION,
                }
            rec = {
                "rep": rep,
                "schema": SCHEMA,
                "schema_version": SCHEMA_VERSION,
                "entrypoint": ENTRYPOINT,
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
                "faults_scope": FAULTS_SCOPE,
                "user_ms": utime * TICK_MS,
                "kernel_ms": stime * TICK_MS,
                "user_kernel_source": USER_KERNEL_SOURCE,
                "tick_ms": TICK_MS_CONST,
                "thread_cpu_ns": thread_cpu_ns,
                "process_cpu_ns": process_cpu_ns,
                "cpu_clock_source": CPU_CLOCK_SOURCE,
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


FIXTURE_CASES = {
    "pass": ({}, {"kt_fn": kt_const(8)}),
    "x": ({}, {"kt_fn": kt_near_x}),
    "y": ({}, {"kt_fn": kt_const(3)}),
    "zprime": ({}, {"kt_fn": kt_cover}),
    "d": ({"ns_mult": {"sefer_hpbmin1": 2.0}}, {"kt_fn": kt_const(8)}),
    "void": ({}, {"observer_zero": True}),
    "zprime_coarse": ({}, {"kt_fn": kt_const(8), "coarse": True}),
    "zprime_transfer": ({}, {"kt_fn": kt_const(8), "transfer": True}),
    "control_fail": ({}, {"kt_fn": kt_const(8), "control_fail": True}),
    "invalid_v1_schema": ({"schema_bad": True}, {"kt_fn": kt_const(8)}),
    "invalid_fault_decrease": ({}, {"kt_fn": kt_const(8), "fault_bad": True}),
}


def generate_case(case, target):
    warm_opt, repeat_opt = FIXTURE_CASES[case]
    warm = _synthetic_series(SCENARIO_W, FIXTURE_REPS, pid_base=10000, **warm_opt)
    repeat = _synthetic_series(SCENARIO_R, FIXTURE_REPS, pid_base=20000, **repeat_opt)
    dst = Path(target) / case
    dst.mkdir(parents=True, exist_ok=True)
    for name, rows in (("warm.jsonl", warm), ("repeat.jsonl", repeat)):
        with open(dst / name, "w", encoding="utf-8", newline="\n") as fh:
            for rec in rows:
                fh.write(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")


def gen_fixtures(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for case in FIXTURE_CASES:
        generate_case(case, out)
    print(f"p617 fixtures written: {len(FIXTURE_CASES)} cases under {out}")


# ---------------------------------------------------------------- selftest
def _reduce_case(case, reps=FIXTURE_REPS):
    base = _HERE / "fixtures" / case
    warm = load_raw(str(base / "warm.jsonl"))
    repeat = load_raw(str(base / "repeat.jsonl"))
    return reduce_both(warm, repeat, reps)


def selftest():
    failures = []
    passed = []

    def check(name, fn):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: {exc}")
        else:
            passed.append(name)

    def expect_validate_fail(name, records, scenario, reps=FIXTURE_REPS):
        try:
            validate_records(records, scenario, "timing", reps)
        except Fail:
            return
        fail(f"{name}: validator accepted an invalid fixture")

    def pos_constants():
        if len(ARMS) != 5 or REPS != 80 or REPEAT_CHAINS != 512:
            fail("frozen arm/rep/repeat constants drifted")
        if (WIN_UPPER, GAP_UPPER, CONTROL_WINDOW, KERNEL_SHARE_HALF) != (
            0.90, 1.10, (0.98, 1.02), 0.50
        ):
            fail("frozen thresholds drifted")
        if (BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, ADEQUACY_MIN_WALL_NS, ADEQUACY_MAX_CI_WIDTH) != (
            10000, 617, 100_000_000, 0.20
        ):
            fail("frozen bootstrap/adequacy constants drifted")
        if JOB_BUDGET != {SCENARIO_W: 268435456, SCENARIO_R: 4194304}:
            fail("Job R cache budget constant drifted")
        if n_steps(SCENARIO_W) != 16 or n_large_steps(SCENARIO_W) != 5:
            fail(f"derived Job W counts drifted: {n_steps(SCENARIO_W)}/{n_large_steps(SCENARIO_W)}")
        if n_steps(SCENARIO_R) != 8192 or n_large_steps(SCENARIO_R) != 2560:
            fail(f"derived Job R counts drifted: {n_steps(SCENARIO_R)}/{n_large_steps(SCENARIO_R)}")
        if P609_REFERENCE["sefer_hpbmin1/sefer"] != (0.5121, 0.5069, 0.5173):
            fail("P609 reference triple drifted")

    def pos_validation_roundtrip():
        validate_records(_synthetic_series(SCENARIO_W, FIXTURE_REPS), SCENARIO_W, "timing", FIXTURE_REPS)
        validate_records(_synthetic_series(SCENARIO_R, FIXTURE_REPS), SCENARIO_R, "timing", FIXTURE_REPS)

    def pos_split_boundaries():
        # exact 0.50 with wt = TICK_NS * 5 and kt = 5 (X: S_lo >= 0.50)
        point, lo, hi, ok, _ = split_share_ci([(2 * TICK_NS * 5, 5) for _ in range(80)])
        if not ok or point != 0.50 or not (lo >= KERNEL_SHARE_HALF):
            fail(f"X boundary unreachable: S={point} lo={lo} hi={hi}")
        # just below 0.50 (Y: S_hi < 0.50)
        point, lo, hi, ok, _ = split_share_ci([(2 * TICK_NS * 5 + 1, 5) for _ in range(80)])
        if not ok or not (hi < KERNEL_SHARE_HALF):
            fail(f"Y boundary unreachable: S={point} lo={lo} hi={hi}")
        # interval covering 0.50 (Z')
        wt = 2 * TICK_NS * 5
        cover = [(wt, 4) for _ in range(40)] + [(wt, 6) for _ in range(40)]
        point, lo, hi, ok, _ = split_share_ci(cover)
        if not ok or not (lo < KERNEL_SHARE_HALF <= hi):
            fail(f"Z' coverage boundary unreachable: S={point} lo={lo} hi={hi}")

    def pos_ratio_threshold_boundaries():
        tcrit = tcrit_975(FIXTURE_REPS - 1)
        def by_for(ratio):
            by = {}
            for rep in range(1, FIXTURE_REPS + 1):
                by[(rep, "a")] = {"ns_per_op": 1000.0 * ratio}
                by[(rep, "b")] = {"ns_per_op": 1000.0}
            return by
        _, _, hi = ratio_ci(by_for(WIN_UPPER), FIXTURE_REPS, "a", "b", tcrit)
        if not hi <= WIN_UPPER:
            fail(f"WIN_UPPER 0.90 boundary not reachable from below: {hi}")
        _, _, hi = ratio_ci(by_for(WIN_UPPER + 1e-6), FIXTURE_REPS, "a", "b", tcrit)
        if not hi > WIN_UPPER:
            fail(f"WIN_UPPER 0.90 boundary not reachable from above: {hi}")
        _, _, hi = ratio_ci(by_for(GAP_UPPER), FIXTURE_REPS, "a", "b", tcrit)
        if not hi <= GAP_UPPER:
            fail(f"GAP_UPPER 1.10 boundary not reachable from below: {hi}")
        _, _, hi = ratio_ci(by_for(GAP_UPPER + 1e-6), FIXTURE_REPS, "a", "b", tcrit)
        if not hi > GAP_UPPER:
            fail(f"GAP_UPPER 1.10 boundary not reachable from above: {hi}")

    def pos_control_window_boundaries():
        def ctrl_ok(ratio):
            by = {}
            for rep in range(1, FIXTURE_REPS + 1):
                by[(rep, "sefer_control")] = {"ns_per_op": 1000.0 * ratio}
                by[(rep, "sefer")] = {"ns_per_op": 1000.0}
            return control_anchor(by, FIXTURE_REPS)[3]
        if not ctrl_ok(0.98) or not ctrl_ok(1.02):
            fail("control window endpoints must be inside [0.98, 1.02]")
        if ctrl_ok(0.979) or ctrl_ok(1.021):
            fail("control window must reject both outside edges")

    def pos_adequacy_boundaries():
        by_r = {}
        for arm in ARMS:
            by_r[(1, arm)] = {"wall_ns": ADEQUACY_MIN_WALL_NS}
        fake_split = (0.5, 0.45, 0.55, True, "")
        wall_ok, width_ok, _, width, _ = adequacy_gate(by_r, 1, fake_split)
        if not wall_ok or not width_ok:
            fail("adequacy boundary exactly at 100 ms / width 0.20 must pass")
        for key in by_r:
            by_r[key]["wall_ns"] = ADEQUACY_MIN_WALL_NS - 1
        wall_ok, _, _, _, _ = adequacy_gate(by_r, 1, fake_split)
        if wall_ok:
            fail("adequacy boundary below 100 ms must fail")
        lo_ok, hi_ok = 0.4, 0.6
        if (hi_ok - lo_ok) > ADEQUACY_MAX_CI_WIDTH:
            fail("width 0.20 boundary must pass")
        if (0.6002 - 0.3998) <= ADEQUACY_MAX_CI_WIDTH:
            fail("width above 0.20 must fail")

    def pos_letter_fixtures():
        expected = {
            "pass": "OUTCOME: X",
            "x": "OUTCOME: X",
            "y": "OUTCOME: Y",
            "zprime": "OUTCOME: Z'",
            "zprime_coarse": "OUTCOME: Z'",
            "zprime_transfer": "OUTCOME: Z'",
            "control_fail": "OUTCOME: Z'",
            "d": "OUTCOME: D",
        }
        for case, token in expected.items():
            text = _reduce_case(case)
            if token not in text:
                fail(f"fixture {case}: expected {token!r}:\n{text[-2500:]}")
            if case == "d":
                for other in ("OUTCOME: X", "OUTCOME: Y", "OUTCOME: Z'"):
                    if other in text:
                        fail(f"fixture d: D must suppress {other}")

    def pos_d_triggers_each_side():
        warm_ok = _synthetic_series(SCENARIO_W, FIXTURE_REPS)
        rep_x = _synthetic_series(SCENARIO_R, FIXTURE_REPS, kt_fn=kt_const(8))
        text = reduce_both(warm_ok, rep_x, FIXTURE_REPS)
        if "OUTCOME: D" in text or "OUTCOME: X" not in text:
            fail("baseline no-D X fixture wrong")
        variants = {
            "i": {"ns_mult": {"sefer_hpbmin1": 2.0}},
            "ii": {"ns_mult": {"sefer_hpbmin1": 0.3}},
            "iii": {"ns_mult": {"sefer": 0.3, "sefer_control": 0.3}},
            "iv": {"ns_mult": {"sefer_control": 1.05}},
        }
        for name, kwargs in variants.items():
            warm = _synthetic_series(SCENARIO_W, FIXTURE_REPS, **kwargs)
            out = reduce_both(warm, rep_x, FIXTURE_REPS)
            if "OUTCOME: D" not in out:
                fail(f"D trigger {name} did not fire:\n{out[-2000:]}")
            if "OUTCOME: X" in out or "OUTCOME: Y" in out or "OUTCOME: Z'" in out:
                fail(f"D trigger {name} did not suppress X/Y/Z'")

    def pos_committed_fixtures_and_drift():
        committed = _HERE / "fixtures"
        import tempfile
        with tempfile.TemporaryDirectory(prefix="p617_fixture_drift_") as td:
            gen_fixtures(td)
            for case in FIXTURE_CASES:
                for name in ("warm.jsonl", "repeat.jsonl"):
                    a = (committed / case / name).read_bytes()
                    b = (Path(td) / case / name).read_bytes()
                    if a != b:
                        fail(f"fixture drift: {case}/{name} ({len(a)} vs {len(b)} bytes)")

    def neg_fixtures():
        for case, scenario, name in (
            ("invalid_v1_schema", SCENARIO_W, "warm.jsonl"),
            ("invalid_fault_decrease", SCENARIO_R, "repeat.jsonl"),
            ("void", SCENARIO_R, "repeat.jsonl"),
        ):
            base = _HERE / "fixtures" / case
            records = load_raw(str(base / name))
            expect_validate_fail(case, records, scenario)

    def _zero_knob(records):
        for rec in records:
            if rec["arm"] in KNOB_ARMS:
                rec["path_oracle"]["observer_count"] = 0
                rec["realloc_advice_attempts"] = 0
                return

    def _permute(records):
        a = next(x for x in records if x["arm"] == "sefer")
        b = next(x for x in records if x["arm"] == "mi")
        a["arm"], b["arm"] = b["arm"], a["arm"]

    def _run1_plus4(records):
        c = next(x for x in records if x["arm"] == "sefer")["realloc_counters"]
        c["realloc_calls"] += 4
        c["realloc_move_dest_small"] += 4
        c["realloc_move_origin_realloc_move"] += 4
        c["realloc_move_bytes"] += 960

    def pos_negative_validations():
        cases = [
            ("o1_conflict", SCENARIO_W, lambda r: r[0]["config"].__setitem__("config_conflicts_delta", 1)),
            ("o1_hpb_min", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer_hpbmin1")["config"]["resolved"].__setitem__("min_bytes", DEFAULT_MIN_BYTES)),
            ("o1_control_tuple", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer_control")["config"]["resolved"].__setitem__("huge_page_realloc_min_bytes", REALLOC_MIN_BYTES)),
            ("o2_zero_knob_W", SCENARIO_W, _zero_knob),
            ("o2_wrong_count_R", SCENARIO_R, lambda r: next(x for x in r if x["arm"] == "sefer_rmmin1")["path_oracle"].__setitem__("observer_count", 1)),
            ("o3_calls", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer")["realloc_counters"].__setitem__("realloc_calls", 17)),
            ("o3_large", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer")["realloc_counters"].__setitem__("realloc_inplace", 9)),
            ("o3_move_identity", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer")["realloc_counters"].__setitem__("realloc_move_dest_small", 12)),
            ("o3_run1_plus4", SCENARIO_W, _run1_plus4),
            ("o4_window_mode", SCENARIO_W, lambda r: r[0]["window"].__setitem__("mode", "repeated_chain")),
            ("o4_window_ops", SCENARIO_R, lambda r: r[0]["window"].__setitem__("ops", 18)),
            ("o4_budget_W_wrong", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "sefer")["window"].__setitem__("cache_budget_bytes", 4194304)),
            ("o4_budget_R_wrong", SCENARIO_R, lambda r: next(x for x in r if x["arm"] == "sefer")["window"].__setitem__("cache_budget_bytes", 268435456)),
            ("o4_budget_mi_not_null", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "mi")["window"].__setitem__("cache_budget_bytes", 0)),
            ("o4_faults_negative", SCENARIO_W, lambda r: r[0].__setitem__("faults_minor", -1)),
            ("o4_user_ms_nonmultiple", SCENARIO_W, lambda r: r[0].__setitem__("user_ms", 5)),
            ("o4_tick_ms", SCENARIO_W, lambda r: r[0].__setitem__("tick_ms", 1)),
            ("o4_faults_scope", SCENARIO_W, lambda r: r[0].__setitem__("faults_scope", "x")),
            ("o4_user_kernel_source", SCENARIO_W, lambda r: r[0].__setitem__("user_kernel_source", "x")),
            ("o4_cpu_clock_source", SCENARIO_W, lambda r: r[0].__setitem__("cpu_clock_source", "x")),
            ("o4_anon_negative", SCENARIO_W, lambda r: r[0].__setitem__("anon_huge_pages_kib", -1)),
            ("o4_thread_cpu_negative", SCENARIO_W, lambda r: r[0].__setitem__("thread_cpu_ns", -1)),
            ("schema_v1", SCENARIO_W, lambda r: r[0].update({"schema": "p609-global-allocator-record", "schema_version": 1})),
            ("schema_p454", SCENARIO_W, lambda r: r[0].update({"schema": "p454-global-allocator-record", "schema_version": 1})),
            ("seed_formula", SCENARIO_W, lambda r: r[0].__setitem__("seed", 999)),
            ("ops_mismatch", SCENARIO_W, lambda r: r[0].__setitem__("ops", 19)),
            ("pairing_checksum", SCENARIO_W, lambda r: next(x for x in r if x["arm"] == "mi").__setitem__("checksum", 1)),
            ("permuted_arm", SCENARIO_W, _permute),
            ("duplicate_pid", SCENARIO_W, lambda r: r[1].__setitem__("process", dict(r[1]["process"], pid=r[0]["process"]["pid"]))),
            ("truncated", SCENARIO_W, lambda r: r.pop()),
            ("nonfinite", SCENARIO_W, lambda r: r[0].__setitem__("ns_per_op", float("inf"))),
        ]
        for name, scenario, fn in cases:
            records = _synthetic_series(scenario, FIXTURE_REPS)
            fn(records)
            expect_validate_fail(name, records, scenario)

    def pos_identity():
        import tempfile
        real_line = (
            "%s  target/p617-warm/bin/sefer\n"
            "%s  target/p617-warm/bin/sefer_rmmin1\n"
            "%s  target/p617-warm/bin/sefer_hpbmin1\n"
            "%s  target/p617-warm/bin/mimalloc\n"
        ) % ("d" * 64, "a" * 64, "b" * 64, "c" * 64)
        bare = "".join(
            "%s  %s\n" % (("d", "a", "b", "c")[i] * 64, name)
            for i, name in enumerate(("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc"))
        )
        machine = (
            "scenario: realloc_x2_warm\n"
            "features: production internals bench-internals\n"
            "git HEAD: " + "0" * 40 + "\n"
            "Cargo.lock SHA-256: " + "0" * 64 + "  Cargo.lock\n"
            "THP enabled: always [madvise] never\n"
            "THP defrag: always defer defer+madvise [madvise] never\n"
        )
        def run(bin_text, machine_text=machine):
            with tempfile.TemporaryDirectory(prefix="p617_identity_") as td:
                d = Path(td)
                (d / "bin.sha256").write_text(bin_text, encoding="utf-8", newline="\n")
                (d / "machine.txt").write_text(machine_text, encoding="utf-8", newline="\n")
                try:
                    identity(str(d), SCENARIO_W)
                except Fail:
                    return False
                return True
        if not run(real_line):
            fail("identity path-form rejected")
        if not run(bare):
            fail("identity bare-name rejected")
        if run(real_line + "e" * 64 + "  bin/extra\n"):
            fail("identity extra binary accepted")
        missing = "".join(l for l in real_line.splitlines(True) if "hpbmin1" not in l)
        if run(missing):
            fail("identity missing binary accepted")
        if run(real_line + "d" * 64 + "  bin/sefer\n"):
            fail("identity duplicate name accepted")
        if run(real_line.replace("d" * 64, "z" * 64, 1)):
            fail("identity non-hex accepted")
        if run(bare, machine.replace("realloc_x2_warm", "realloc_x2_warm_repeat")):
            fail("identity scenario mismatch accepted")

    def pos_collect_roundtrip():
        import tempfile
        reps = 3
        scenario = SCENARIO_W
        with tempfile.TemporaryDirectory(prefix="p617_collect_") as td:
            out = Path(td)
            (out / "host.txt").write_text("synthetic-host\n", encoding="utf-8", newline="\n")
            records = _synthetic_series(scenario, reps)
            by = {(r["rep"], r["arm"]): r for r in records}
            order = []
            for rep in range(1, reps + 1):
                for pos, label in enumerate(order_for(scenario, rep), 1):
                    order.append(f"timing\t{rep}\t{pos}\t{label}\n")
                    rec = dict(by[(rep, label)])
                    rec.pop("rep")
                    base = out / f"timing_{scenario}_{label}_rep{rep}"
                    with open(str(base) + ".stdout", "w", encoding="utf-8", newline="\n") as fh:
                        fh.write("RESULT stub=true\nRESULT fake_judge=true\n")
                        fh.write(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")
                    (out / f"timing_{scenario}_{label}_rep{rep}.status").write_text(
                        "0\n", encoding="utf-8", newline="\n"
                    )
            (out / "order.txt").write_text("".join(order), encoding="utf-8", newline="\n")
            collect(scenario, str(out), reps)
            validate_file(str(out / "raw.jsonl"), scenario, "timing", reps)
            path = out / f"timing_{scenario}_sefer_rep1.stdout"
            good = path.read_text(encoding="utf-8")
            path.write_text("result broken=1\n" + good, encoding="utf-8", newline="\n")
            try:
                collect(scenario, str(out), reps)
            except Fail:
                pass
            else:
                fail("collect accepted malformed preamble")
            path.write_text(good + '{"second":true}\n', encoding="utf-8", newline="\n")
            try:
                collect(scenario, str(out), reps)
            except Fail:
                pass
            else:
                fail("collect accepted two JSON lines")
            path.write_text(good, encoding="utf-8", newline="\n")
            lines = (out / "order.txt").read_text(encoding="utf-8").splitlines()
            lines[0] = "timing\t1\t7\tmi"
            (out / "order.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            try:
                collect(scenario, str(out), reps)
            except Fail:
                pass
            else:
                fail("collect accepted corrupted order.txt")

    def pos_slot_contract():
        check_slot_yml_contract()

    check("frozen constants and derived counts", pos_constants)
    check("synthetic roundtrip validation W/R", pos_validation_roundtrip)
    check("split S boundaries both sides (X/Y/Z')", pos_split_boundaries)
    check("ratio thresholds both sides (0.90 / 1.10)", pos_ratio_threshold_boundaries)
    check("control window boundaries both sides", pos_control_window_boundaries)
    check("adequacy boundaries both sides", pos_adequacy_boundaries)
    check("committed fixtures outcome letters (X/Y/Z'/D)", pos_letter_fixtures)
    check("D triggers each and D suppresses X/Y/Z'", pos_d_triggers_each_side)
    check("committed fixtures byte-equality drift guard", pos_committed_fixtures_and_drift)
    check("negative fixtures (void, v1 schema, fault decrease)", neg_fixtures)
    check("negative oracle/mutation validations", pos_negative_validations)
    check("identity by basename both forms + negatives", pos_identity)
    check("collect fail-closed roundtrip + negatives", pos_collect_roundtrip)
    check("slot yml contract", pos_slot_contract)

    if failures:
        for item in failures:
            print(f"FAIL: {item}")
        raise SystemExit(1)
    print(f"p617 selftest ok: {len(passed)} checks passed")
    for name in passed:
        print(f"  ok: {name}")


def _usage():
    print(
        "usage: p617_slot_tools.py --selftest | --emul | "
        "validate RAW.jsonl SCENARIO KIND REPS | "
        "reduce RAW.jsonl SCENARIO KIND REPS | "
        "reduce --both WARM.jsonl REPEAT.jsonl REPS | "
        "collect SCENARIO OUTDIR [REPS] | identity DIR SCENARIO | "
        "gen-fixtures OUTDIR",
        file=sys.stderr,
    )
    raise SystemExit(2)


def main(argv):
    if not argv or argv[0] == "--selftest":
        selftest()
        return 0
    cmd = argv[0]
    try:
        if cmd == "--emul":
            sys.path.insert(0, str(_HERE))
            import p617_slot_shell_emul  # noqa: E402
            return p617_slot_shell_emul.emul()
        if cmd == "validate":
            if len(argv) != 5:
                _usage()
            raw, scenario, kind, reps_s = argv[1:]
            validate_file(raw, scenario, kind, int(reps_s))
            return 0
        if cmd == "reduce":
            if len(argv) >= 2 and argv[1] == "--both":
                if len(argv) != 5:
                    _usage()
                warm_raw, repeat_raw, reps_s = argv[2:]
                reps = int(reps_s)
                warm = load_raw(warm_raw)
                repeat = load_raw(repeat_raw)
                sys.stdout.write(reduce_both(warm, repeat, reps))
                return 0
            if len(argv) != 5:
                _usage()
            raw, scenario, kind, reps_s = argv[1:]
            if kind != "timing":
                fail(f"unknown kind {kind!r}")
            sys.stdout.write(reduce_single(load_raw(raw), scenario, int(reps_s)))
            return 0
        if cmd == "collect":
            if len(argv) not in (3, 4):
                _usage()
            scenario, out_dir = argv[1], argv[2]
            reps = int(argv[3]) if len(argv) == 4 else REPS
            collect(scenario, out_dir, reps)
            return 0
        if cmd == "identity":
            if len(argv) != 3:
                _usage()
            identity(argv[1], argv[2])
            return 0
        if cmd == "gen-fixtures":
            if len(argv) != 2:
                _usage()
            gen_fixtures(argv[1])
            return 0
    except Fail as exc:
        print(f"p617 {cmd}: {exc}", file=sys.stderr)
        return 1
    _usage()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
