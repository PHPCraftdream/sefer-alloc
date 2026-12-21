#!/usr/bin/env python3
"""P624 slot package core (task #547): constants, oracles, collection, identity.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2; parent card 165). Standard library only; no cargo, no
measurements, no network. Run with `python -B -I -X utf8`.

IMPORTED (frozen modules, never copied):
  - docs/perf/p609/p609_slot_tools.py: Fail/fail, strict_json_loads, key-set
    helpers, tcrit_975, _ratio_ci (paired geometric-mean log-ratio 95%
    Student-t interval), chain_steps / n_steps / n_large_steps / SMALL_MAX
    (derived from the frozen workload, never hardcoded);
  - docs/perf/p610/p610_slot_tools.py: parse_raw (zero or more
    `RESULT key=value` preamble lines + EXACTLY ONE final JSON record,
    fail-closed);
  - docs/perf/p624/p624_order_audit.py: normalize_cpu (the exact Revision 2
    CPU-class normalization rule; never copied).

P624 changes relative to P617 (design sections 2.2, 2.3, 2.5):
  - ABBA mirrored arm order from p601.order_for (same order for both jobs);
  - Job R window R = 1024 chains (window.repeat_chains 1024, window.ops
    18 * 1024 = 18432, O2 knob fresh-advice == 1024, O3 16 * 1024 = 16384
    realloc calls and 5 * 1024 = 5120 Large steps);
  - O5r recorded CPU class from machine.txt (normalized model string;
    fail-closed ONLY when the class is undefined/unparsed/missing; no frozen
    class equality check, no class retry, no class attempt cap);
  - same `p617-global-allocator-record` v2 schema and field set; v1 rejected.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent / "p609"))
sys.path.insert(0, str(_HERE.parent / "p610"))
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import p609_slot_tools as p609  # noqa: E402  (frozen P609 tooling, imported)
import p610_slot_tools as p610  # noqa: E402  (frozen P610 parse_raw, imported)
import p624_order_audit as oa  # noqa: E402  (P624 normalization rule, imported)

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
REPEAT_CHAINS = 1024
SCENARIO_W = "realloc_x2_warm"
SCENARIO_R = "realloc_x2_warm_repeat"
TIMING_SCENARIOS = (SCENARIO_W, SCENARIO_R)
JOB_REPEAT = {SCENARIO_W: 1, SCENARIO_R: REPEAT_CHAINS}
JOB_MODE = {SCENARIO_W: "single_chain", SCENARIO_R: "repeated_chain"}
JOB_BUDGET = {SCENARIO_W: 268435456, SCENARIO_R: 4194304}
BASE_SCENARIO = SCENARIO_W
MIB = 1 << 20
REALLOC_MIN_BYTES = MIB
DEFAULT_MIN_BYTES = 8 * MIB

# ---- frozen decision thresholds (design section 3; unchanged from P617) ----
WIN_UPPER = 0.90
GAP_UPPER = 1.10
CONTROL_WINDOW = (0.98, 1.02)
KERNEL_SHARE_HALF = 0.50
BOOTSTRAP_RESAMPLES = 10000
BOOTSTRAP_SEED = 617
ADEQUACY_MIN_WALL_NS = 100_000_000
ADEQUACY_MAX_CI_WIDTH = 0.20
TICK_MS = 10
TICK_NS = 10_000_000

# ---- Revision 2 class stratification constants (design sections 2.3/2.7) ---
P609_WARM_CLASS = "AMD EPYC 9V74 80-Core Processor"
N_MIN = 3
M_MAX = 60
TARGET_CLASSES = (
    "INTEL(R) XEON(R) PLATINUM 8573C",
    "AMD EPYC 7763 64-Core Processor",
    "AMD EPYC 9V74 80-Core Processor",
    "Intel(R) Xeon(R) 6973P-C",
    "Intel(R) Xeon(R) 6975P-C",
    "AMD EPYC 9V45 96-Core Processor",
)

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
        "sefer": ("p624_global_allocator_sefer", "SeferAlloc"),
        "sefer_control": ("p624_global_allocator_sefer", "SeferAlloc"),
        "sefer_rmmin1": ("p624_global_allocator_sefer_rmmin1", "SeferAlloc"),
        "sefer_hpbmin1": ("p624_global_allocator_sefer_hpbmin1", "SeferAlloc"),
        "mi": ("p624_global_allocator_mimalloc", "mimalloc::MiMalloc"),
    },
    SCENARIO_R: {
        "sefer": ("p624_global_allocator_sefer_b4m", "SeferAlloc"),
        "sefer_control": ("p624_global_allocator_sefer_b4m", "SeferAlloc"),
        "sefer_rmmin1": ("p624_global_allocator_sefer_rmmin1_b4m", "SeferAlloc"),
        "sefer_hpbmin1": ("p624_global_allocator_sefer_hpbmin1_b4m", "SeferAlloc"),
        "mi": ("p624_global_allocator_mimalloc", "mimalloc::MiMalloc"),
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


# ------------------------------------------------------------------- order
def order_for(rep):
    """ABBA mirrored cycle from p601.order_for (design section 2.2)."""
    shift = ((rep - 1) // 2) % len(ARMS)
    shifted = ARMS[shift:] + ARMS[:shift]
    return tuple(reversed(shifted)) if rep % 2 == 0 else shifted


def order_for_scenario(scenario, rep):
    if scenario not in TIMING_SCENARIOS:
        fail(f"order_for_scenario: invalid scenario {scenario!r}")
    return order_for(rep)


def expected_block(scenario, reps=REPS):
    if scenario not in TIMING_SCENARIOS:
        fail(f"expected_block: invalid scenario {scenario!r}")
    if not _is_int(reps) or reps < 1:
        fail(f"expected_block: reps must be a positive integer, got {reps!r}")
    out = []
    for rep in range(1, reps + 1):
        for pos, label in enumerate(order_for(rep), 1):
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


# ----------------------------------------------------- class normalization
def normalize_class(raw):
    """O5r class key via p624_order_audit.normalize_cpu (never copied)."""
    if not isinstance(raw, str) or raw.strip() == "" \
            or raw.strip().lower() in ("null", "none"):
        fail(f"O5r CPU class undefined/unparsed: {raw!r}")
    try:
        result = oa.normalize_cpu(raw)
    except Exception as exc:  # noqa: BLE001  (AssertionError and any parse error)
        fail(f"O5r CPU class undefined/unparsed: {raw!r} ({exc})")
    if not isinstance(result, str) or not result.strip():
        fail(f"O5r CPU class undefined/unparsed: {raw!r}")
    return result


def parse_machine_class(text):
    """Parse the CPU model field of machine.txt (cpu_model preferred, then
    cpu) and return its normalized O5r class key. No frozen-class equality.
    Only horizontal whitespace is consumed after the colon so a blank
    `cpu_model:` line fails closed instead of reading the next line; when a
    `cpu_model:` line exists but is empty/blank it never falls back to
    `cpu:`."""
    if not isinstance(text, str):
        fail("O5r machine.txt is not text")
    match = re.search(r"^cpu_model:[ \t]*(.*)$", text, re.M)
    if match is None:
        match = re.search(r"^cpu:[ \t]*(.*)$", text, re.M)
    if match is None:
        fail("O5r machine.txt is missing a CPU model field (cpu_model: or cpu:)")
    raw = match.group(1).strip()
    if not raw:
        fail("O5r CPU class undefined/unparsed: empty CPU model field")
    return normalize_class(raw)


def parse_machine_fields(text):
    """key -> value map from `key: value` lines (split first colon, strip)."""
    fields = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if not key:
            continue
        fields[key] = value.strip()
    return fields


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
            f"(P624 requires {SCHEMA!r} v{SCHEMA_VERSION}; v1 schemas are rejected)"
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
        fail(f"unknown kind {kind!r}: the P624 slot runs only timing jobs")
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


def validate_file(path, scenario, kind, reps, machine_path=None):
    if machine_path is None:
        machine = Path(path).resolve().parent / "machine.txt"
    else:
        machine = Path(machine_path)
    if not machine.is_file():
        fail(f"O5r validation: missing {machine}")
    class_key = parse_machine_class(machine.read_text(encoding="utf-8"))
    validate_records(load_raw(path), scenario, kind, reps)
    print(
        f"p624 validation ok: {int(reps) * len(ARMS)} records, kind={kind} "
        f"scenario={scenario} schema={SCHEMA} v{SCHEMA_VERSION}, class={class_key}"
    )


# ------------------------------------------------------------ collect (raw)
def collect(scenario, out_dir, reps=REPS):
    """Fail-closed collection: O5r machine.txt class parse, P610 parse_raw
    contract per raw .stdout file, status files, and the ABBA order.txt
    block journal (block-local positions 1..5)."""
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
    machine_path = out / "machine.txt"
    if not machine_path.is_file():
        fail(f"collect: O5r missing {machine_path}")
    class_key = parse_machine_class(machine_path.read_text(encoding="utf-8"))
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
        fail("collect: order.txt block journal does not match the frozen ABBA mirror cycle")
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
    print(
        f"p624 collect ok: {len(rows)} records -> {raw_path} "
        f"(host={host}, class={class_key})"
    )


# ------------------------------------------------ post-dispatch identity
BIN_NAMES = {"sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc"}
MACHINE_REQUIRED_TOKENS = (
    "features: production internals bench-internals",
    "git HEAD: ",
    "dispatch_seed: ",
    "Cargo.lock SHA-256: ",
    "THP enabled: ",
    "THP defrag: ",
    "scenario: ",
    "cpu_vcpus: ",
    "cpu_flags: ",
    "cpu_microcode: ",
    "kernel: ",
    "NUMA: ",
    "runner_image: ",
)


def identity_data(dir_path, scenario):
    """Low-level post-dispatch identity check (reused by the digest)."""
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
    if set(entries) != BIN_NAMES:
        fail(
            f"identity oracle: bin.sha256 must list exactly {sorted(BIN_NAMES)}, "
            f"got {sorted(entries)}"
        )
    if len(set(entries.values())) != len(entries):
        fail("identity oracle: two binaries share one sha256 digest")
    text = machine.read_text(encoding="utf-8")
    lines = text.splitlines()
    for token in MACHINE_REQUIRED_TOKENS:
        if not any(line.startswith(token) for line in lines):
            fail(f"identity oracle: machine.txt is missing a '{token}' line")
    if not any(line.startswith("cpu_model:") or line.startswith("cpu:")
               for line in lines):
        fail("identity oracle: machine.txt is missing a CPU model field (cpu_model: or cpu:)")
    scenario_line = next(line for line in lines if line.startswith("scenario: "))
    if scenario_line.split(":", 1)[1].strip() != scenario:
        fail(f"identity oracle: machine.txt scenario mismatch (expected {scenario})")
    class_key = parse_machine_class(text)
    return {
        "entries": entries,
        "class": class_key,
        "machine_fields": parse_machine_fields(text),
    }


def identity(dir_path, scenario, quiet=False):
    data = identity_data(dir_path, scenario)
    if not quiet:
        print(
            f"p624 identity ok: {sorted(data['entries'])} "
            f"scenario={scenario} class={data['class']}"
        )
    return data
