#!/usr/bin/env python3
"""P454 installed-`#[global_allocator]` slot validator / reducer / selftest.

Task #454; design `docs/perf/P454_P410_GLOBAL_ALLOCATOR_DESIGN.md`; slot
`docs/perf/p454/p454_slot.yml` (manual-dispatch only). Standard library only;
no cargo, no measurements, no network. Run with `python -B -I`.

Subcommands:
  validate RAW.jsonl SCENARIO KIND REPS
      Fail-closed validation of ONE job's raw record series. KIND is
      `timing` (scenarios realloc_x2_cold/realloc_x2_warm/realloc_x1p25) or
      `guard` (scenario phase). Arms are sefer, sefer_rmmin1, mi (one fresh
      process per arm per rep). Checks the exact rep x arm grid, unique
      process pids, schema, R26-4 config evidence (independently expected
      requested tuple == dbg_resolved_thp_tuple readback == process/runtime
      tuple, zero config/tuple conflict deltas), the path telemetry (BOTH
      Sefer arms have observer_present=true and a numeric ReallocMove
      fresh-advice attempt delta over the same timed window; rmmin1 x2 > 0
      and x1p25 == 0 are hard fail-closed oracles; plain sefer is numeric
      without any asserted value; mi observer count is null — never 0),
      realloc-counter shape, and deterministic same-rep seed/ops/checksum
      pairing.
  reduce RAW.jsonl SCENARIO KIND REPS
      Validate, then print the paired geometric-mean log-ratio 95% Student-t
      interval table (root ns_per_op; two-sided tcrit computed from scratch),
      dual RSS rule (breach iff median ratio > 1.10 AND delta > 64 MiB vs
      sefer), and owner criterion flags. Numbers only; the owner decides.
  --selftest
      Runs positive synthetic fixtures through validate/reduce and the
      required negative cases: non-finite JSON literals and timed fields,
      missing activation, config conflict, permuted arm, truncated series
      (plus plain-sefer missing-observer and x1p25 nonzero-attempt controls).
      Touches no repository result file and runs no binary.

Every deviation exits non-zero. Nothing here fabricates a missing value:
an absent observer (mi) is JSON null, never 0; both Sefer observers are
available because those binaries require bench-internals and must report a
numeric delta.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

SCHEMA = "p454-global-allocator-record"
SCHEMA_VERSION = 1
ENTRYPOINT = "installed_global_allocator"
ARMS = ("sefer", "sefer_rmmin1", "mi")
TIMING_SCENARIOS = ("realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25")
GUARD_SCENARIOS = ("phase",)
X2_SCENARIOS = ("realloc_x2_cold", "realloc_x2_warm")
REALLOC_MIN_BYTES = 1 << 20
DEFAULT_MIN_BYTES = 8 << 20
RSS_RATIO_RULE = 1.10
RSS_DELTA_MIB = 64.0
MIB = 1 << 20

ARM_META = {
    "sefer": ("p454_global_allocator_sefer", "SeferAlloc"),
    "sefer_rmmin1": ("p454_global_allocator_sefer_rmmin1", "SeferAlloc"),
    "mi": ("p454_global_allocator_mimalloc", "mimalloc::MiMalloc"),
}
BINARY_ARM = {meta[0]: arm for arm, meta in ARM_META.items()}

TOP_KEYS = {
    "rep", "schema", "schema_version", "entrypoint", "scenario", "arm",
    "binary", "global_allocator", "seed", "scale", "ops", "wall_ns",
    "ns_per_op", "peak_rss", "end_rss", "checksum", "process", "config",
    "path_oracle", "realloc_counters", "realloc_advice_attempts",
    "realloc_advice_applicable",
}
PROCESS_KEYS = {"pid", "os", "isolation", "binary", "global_allocator"}
CONFIG_KEYS = {
    "applicable", "knob", "requested_realloc_min_bytes", "configured_at",
    "requested", "resolved", "process", "config_conflicts_delta",
    "tuple_conflicts_delta", "requested_source", "resolved_source",
    "process_source",
}
TUPLE_KEYS = {
    "mode", "min_bytes", "budget_bytes", "gradient", "extent", "origins",
    "huge_page_realloc_min_bytes",
}
PATH_KEYS = {"observer_name", "observer_present", "observer_count",
             "advice_applicable"}
COUNTER_KEYS = (
    "realloc_calls", "realloc_inplace", "realloc_move_dest_small",
    "realloc_move_dest_large_realloc_move", "realloc_move_dest_large_alloc",
    "realloc_move_bytes", "realloc_move_origin_realloc_move",
    "realloc_move_origin_alloc",
)
COUNTER_OBJ_KEYS = set(COUNTER_KEYS) | {"scope", "instrumentation"}
SCOPE = "process_wide_delta_window_timer_start_to_stop"
SEFER_INSTRUMENTATION = "bench_internals_on_times_include_overhead"
MI_INSTRUMENTATION = "not_applicable_non_sefer_global_allocator"
CONFIGURED_AT = "global_allocator_static_init_before_first_allocation"
OBSERVER_NAME = "fresh_advice_realloc_move_attempts"


class Fail(Exception):
    """Fail-closed validation/reduction error."""


def fail(msg: str) -> None:
    raise Fail(msg)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_finite_num(v) -> bool:
    # ints are always finite; only floats can be NaN/Infinity from JSON.
    return _is_num(v) and (isinstance(v, int) or math.isfinite(v))


def _keys_exact(obj, expected, what: str) -> None:
    if not isinstance(obj, dict):
        fail(f"{what}: expected JSON object")
    got = set(obj.keys())
    if got != expected:
        missing = sorted(expected - got)
        extra = sorted(got - expected)
        fail(f"{what}: schema key mismatch (missing={missing}, extra={extra})")


def _no_dup_pairs(pairs):
    seen = set()
    for key, value in pairs:
        if key in seen:
            fail(f"duplicate JSON key: {key}")
        seen.add(key)
    return dict(pairs)


def _reject_json_constant(token: str):
    fail(f"non-finite JSON constant is not allowed: {token}")


def strict_json_loads(text: str, what: str):
    try:
        return json.loads(text, object_pairs_hook=_no_dup_pairs,
                          parse_constant=_reject_json_constant)
    except Fail:
        raise
    except json.JSONDecodeError as exc:
        fail(f"{what}: invalid JSON: {exc}")


def _tuple_expected(arm: str, os_name: str, knob: int | None):
    mode = "Always" if os_name == "linux" else "Off"
    return {
        "mode": mode,
        "min_bytes": DEFAULT_MIN_BYTES,
        "budget_bytes": 0,
        "gradient": "CAUTIOUS",
        "extent": "PayloadPrefix",
        "origins": "Both",
        "huge_page_realloc_min_bytes": knob,
    }


def _check_config(rec, arm: str, pid_label: str) -> None:
    process = rec["process"]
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
    expected_knob = REALLOC_MIN_BYTES if arm == "sefer_rmmin1" else None
    if cfg["knob"] != "huge_page_realloc_min_bytes":
        fail(f"{pid_label}: config.knob must name LargeCacheConfig::huge_page_realloc_min_bytes")
    if cfg["requested_realloc_min_bytes"] != expected_knob:
        fail(
            f"{pid_label}: config.requested_realloc_min_bytes={cfg['requested_realloc_min_bytes']!r} "
            f"does not match arm {arm} (want {expected_knob!r})"
        )
    if cfg["configured_at"] != CONFIGURED_AT:
        fail(f"{pid_label}: config.configured_at must be {CONFIGURED_AT!r}")
    if cfg["requested_source"] != "independent_expected_tuple_literal":
        fail(f"{pid_label}: config.requested_source mismatch")
    if cfg["resolved_source"] != "LargeCacheConfig::dbg_resolved_thp_tuple":
        fail(f"{pid_label}: config.resolved_source mismatch")
    if cfg["process_source"] != "ThpRuntime::current":
        fail(f"{pid_label}: config.process_source mismatch")
    expected = _tuple_expected(arm, process["os"], expected_knob)
    for field in ("requested", "resolved", "process"):
        tuple_obj = cfg[field]
        _keys_exact(tuple_obj, TUPLE_KEYS, f"{pid_label}: config.{field}")
        if tuple_obj != expected:
            fail(
                f"{pid_label}: config.{field} tuple {tuple_obj!r} disagrees with "
                f"the independently expected tuple {expected!r}"
            )
    if cfg["requested"] != cfg["resolved"]:
        fail(f"{pid_label}: requested tuple disagrees with dbg_resolved_thp_tuple")
    if cfg["process"] != cfg["resolved"]:
        fail(f"{pid_label}: process/runtime tuple disagrees with resolved tuple")
    for key in ("config_conflicts_delta", "tuple_conflicts_delta"):
        val = cfg[key]
        if not _is_int(val) or val != 0:
            fail(f"{pid_label}: config.{key} must be integer 0, got {val!r}")


def _check_path_oracle(rec, arm: str, scenario: str, pid_label: str) -> None:
    po = rec["path_oracle"]
    _keys_exact(po, PATH_KEYS, f"{pid_label}: path_oracle")
    root_attempts = rec["realloc_advice_attempts"]
    root_applicable = rec["realloc_advice_applicable"]
    if arm == "mi":
        if po["observer_count"] == 0 or root_attempts == 0:
            fail(
                f"{pid_label}: mi has no Sefer observer: observer count must be "
                "null (absent), never 0"
            )
        if po["observer_name"] is not None or po["observer_present"] is not False \
                or po["observer_count"] is not None or po["advice_applicable"] is not False:
            fail(f"{pid_label}: mi path_oracle must be all null/false (no observer)")
        if root_attempts is not None or root_applicable is not False:
            fail(f"{pid_label}: mi root advice fields must be null/false")
        return
    # Both Sefer binaries are built with bench-internals: the observer is
    # present and both arms report a numeric ReallocMove fresh-advice delta
    # over the same timed window. No numeric value is asserted for plain
    # sefer; only rmmin1 has the workload-specific activation oracle.
    if po["observer_name"] != OBSERVER_NAME:
        fail(f"{pid_label}: {arm} path_oracle.observer_name mismatch")
    if po["observer_present"] is not True:
        fail(f"{pid_label}: {arm} path telemetry observer missing (Sefer binaries require bench-internals)")
    count = po["observer_count"]
    if not _is_int(count) or count < 0:
        fail(
            f"{pid_label}: {arm} observer_count must be a nonnegative integer, "
            f"got {count!r}"
        )
    if not isinstance(po["advice_applicable"], bool):
        fail(f"{pid_label}: {arm} path_oracle.advice_applicable must be boolean")
    if arm == "sefer":
        # No unrequested plain-sefer count oracle: accept any nonnegative
        # integer, but the oracle field itself stays false (the shipped
        # 8 MiB Alloc/ReallocMove minimum is not exercised by these workloads).
        if po["advice_applicable"] is not False:
            fail(f"{pid_label}: plain sefer path_oracle.advice_applicable must be false")
        if root_attempts != count or root_applicable is not False:
            fail(f"{pid_label}: plain sefer root advice fields disagree with path_oracle")
        return
    expected_applicable = scenario in X2_SCENARIOS
    if po["advice_applicable"] is not expected_applicable:
        fail(
            f"{pid_label}: sefer_rmmin1 advice_applicable must be {expected_applicable} "
            f"for {scenario}"
        )
    if scenario in X2_SCENARIOS and count <= 0:
        fail(f"{pid_label}: missing activation: sefer_rmmin1 {scenario} requires advice attempts > 0, got {count}")
    if scenario == "realloc_x1p25" and count != 0:
        fail(f"{pid_label}: sefer_rmmin1 realloc_x1p25 requires advice attempts == 0, got {count}")
    if root_attempts != count or root_applicable is not expected_applicable:
        fail(f"{pid_label}: root advice fields disagree with path_oracle")


def _check_counters(rec, arm: str, scenario: str, pid_label: str) -> None:
    counters = rec["realloc_counters"]
    _keys_exact(counters, COUNTER_OBJ_KEYS, f"{pid_label}: realloc_counters")
    if counters["scope"] != SCOPE:
        fail(f"{pid_label}: realloc_counters.scope mismatch")
    if arm == "mi":
        for key in COUNTER_KEYS:
            if counters[key] is not None:
                fail(f"{pid_label}: mi realloc_counters.{key} must be null")
        if counters["instrumentation"] != MI_INSTRUMENTATION:
            fail(f"{pid_label}: mi realloc_counters.instrumentation mismatch")
        return
    for key in COUNTER_KEYS:
        val = counters[key]
        if not _is_int(val) or val < 0:
            fail(f"{pid_label}: {arm} realloc_counters.{key} must be a nonnegative integer, got {val!r}")
    if counters["instrumentation"] != SEFER_INSTRUMENTATION:
        fail(f"{pid_label}: {arm} realloc_counters.instrumentation mismatch")
    if scenario in TIMING_SCENARIOS and counters["realloc_calls"] <= 0:
        fail(f"{pid_label}: {arm} timing chain must observe realloc_calls > 0")


def _validate_record(rec, scenario: str, kind: str, reps: int, seen: dict,
                     pids: set) -> None:
    _keys_exact(rec, TOP_KEYS, "record")
    if rec["schema"] != SCHEMA or rec["schema_version"] != SCHEMA_VERSION:
        fail(f"record schema mismatch: {rec['schema']!r} v{rec['schema_version']!r}")
    if rec["entrypoint"] != ENTRYPOINT:
        fail(f"record entrypoint must be {ENTRYPOINT!r} (installed #[global_allocator])")
    rep = rec["rep"]
    if not _is_int(rep) or not 1 <= rep <= reps:
        fail(f"bad rep field: {rep!r}")
    arm = rec["arm"]
    if arm not in ARMS:
        fail(f"bad arm field: {arm!r}")
    key = (rep, arm)
    if key in seen:
        fail(f"duplicate record rep={rep} arm={arm}")
    seen[key] = rec
    if rec["scenario"] != scenario:
        fail(f"rep={rep} arm={arm}: scenario {rec['scenario']!r} != {scenario!r}")
    expected_binary, expected_allocator = ARM_META[arm]
    if rec["binary"] != expected_binary:
        fail(f"rep={rep} arm={arm}: binary {rec['binary']!r} != {expected_binary!r} (permuted arm?)")
    if rec["global_allocator"] != expected_allocator:
        fail(
            f"rep={rep} arm={arm}: global_allocator {rec['global_allocator']!r} "
            f"!= {expected_allocator!r} (permuted arm?)"
        )
    if not _is_int(rec["seed"]) or rec["seed"] <= 0:
        fail(f"rep={rep} arm={arm}: seed must be a positive integer")
    scale = rec["scale"]
    if not _is_finite_num(scale):
        fail(f"rep={rep} arm={arm}: scale must be a finite number 1.0 for P454, got {scale!r}")
    if scale != 1.0:
        fail(f"rep={rep} arm={arm}: scale must be 1.0 for P454, got {scale!r}")
    ops = rec["ops"]
    wall_ns = rec["wall_ns"]
    ns_per_op = rec["ns_per_op"]
    if not _is_int(ops) or ops <= 0:
        fail(f"rep={rep} arm={arm}: ops must be a positive integer")
    if scenario in X2_SCENARIOS and ops != 18:
        fail(f"rep={rep} arm={arm}: {scenario} ops must be 18 (1 alloc + 16 realloc + 1 free), got {ops}")
    if scenario == "realloc_x1p25" and ops != 34:
        fail(f"rep={rep} arm={arm}: realloc_x1p25 ops must be 34 (1 alloc + 32 realloc + 1 free), got {ops}")
    if isinstance(wall_ns, float) and not math.isfinite(wall_ns):
        fail(f"rep={rep} arm={arm}: wall_ns must be a finite positive integer, got {wall_ns!r}")
    if not _is_int(wall_ns) or wall_ns <= 0:
        fail(f"rep={rep} arm={arm}: wall_ns must be a positive integer, got {wall_ns!r}")
    if not _is_finite_num(ns_per_op):
        fail(f"rep={rep} arm={arm}: ns_per_op must be a finite positive number, got {ns_per_op!r}")
    if ns_per_op <= 0:
        fail(f"rep={rep} arm={arm}: ns_per_op must be positive, got {ns_per_op!r}")
    try:
        implied = wall_ns / ops
    except OverflowError:
        fail(f"rep={rep} arm={arm}: wall_ns/ops is not finite (wall_ns too large)")
    if not math.isfinite(implied) or implied <= 0:
        fail(f"rep={rep} arm={arm}: wall_ns/ops must be finite and positive, got {implied!r}")
    if abs(ns_per_op - implied) > max(0.01, 0.001 * implied):
        fail(f"rep={rep} arm={arm}: ns_per_op {ns_per_op!r} disagrees with wall_ns/ops {implied!r}")
    for field in ("peak_rss",):
        val = rec[field]
        if not _is_int(val) or val <= 0:
            fail(f"rep={rep} arm={arm}: {field} must be a positive integer, got {val!r}")
    for field in ("end_rss", "checksum"):
        val = rec[field]
        if not _is_int(val) or val < 0:
            fail(f"rep={rep} arm={arm}: {field} must be a nonnegative integer, got {val!r}")

    pid_label = f"rep={rep} arm={arm}"
    process = rec["process"]
    _keys_exact(process, PROCESS_KEYS, f"{pid_label}: process")
    pid = process["pid"]
    if not _is_int(pid) or pid <= 0:
        fail(f"{pid_label}: process.pid must be a positive integer, got {pid!r}")
    if pid in pids:
        fail(f"{pid_label}: duplicate process.pid {pid} (arms must be process-isolated)")
    pids.add(pid)
    if process["os"] not in ("linux", "windows", "macos", "android", "ios", "freebsd",
                             "openbsd", "netbsd", "dragonfly", "other"):
        # std::env::consts::OS is a non-empty descriptive string; accept any
        # non-empty string but keep the expected mode rule below.
        if not isinstance(process["os"], str) or not process["os"]:
            fail(f"{pid_label}: process.os must be a non-empty string")
    if process["isolation"] != "one_arm_per_process":
        fail(f"{pid_label}: process.isolation must be 'one_arm_per_process'")
    if process["binary"] != expected_binary or process["global_allocator"] != expected_allocator:
        fail(f"{pid_label}: process identity disagrees with arm {arm} (permuted arm?)")

    _check_config(rec, arm, pid_label)
    _check_path_oracle(rec, arm, scenario, pid_label)
    _check_counters(rec, arm, scenario, pid_label)


def validate_records(records, scenario: str, kind: str, reps: int) -> None:
    if kind == "timing":
        scenarios = TIMING_SCENARIOS
    elif kind == "guard":
        scenarios = GUARD_SCENARIOS
    else:
        fail(f"unknown kind {kind!r}")
    if scenario not in scenarios:
        fail(f"scenario {scenario!r} is not valid for kind {kind!r}")
    if not _is_int(reps) or reps < 1:
        fail(f"reps must be a positive integer, got {reps!r}")
    expected_total = reps * len(ARMS)
    if len(records) != expected_total:
        fail(f"truncated/series size mismatch: expected {expected_total} records, got {len(records)}")
    seen = {}
    pids = set()
    for rec in records:
        if not isinstance(rec, dict):
            fail("record is not a JSON object")
        # rep is expected as an injected integer field; validate presence
        # early so the error names the missing field.
        if "rep" not in rec:
            fail("record missing injected rep field")
        _validate_record(rec, scenario, kind, reps, seen, pids)
    for rep in range(1, reps + 1):
        for arm in ARMS:
            if (rep, arm) not in seen:
                fail(f"missing record rep={rep} arm={arm}")
        seed = seen[(rep, "sefer")]["seed"]
        ops = seen[(rep, "sefer")]["ops"]
        checksum = seen[(rep, "sefer")]["checksum"]
        for arm in ARMS:
            rec = seen[(rep, arm)]
            if rec["seed"] != seed:
                fail(f"rep={rep}: seed mismatch between sefer and {arm}")
            if rec["ops"] != ops:
                fail(f"rep={rep}: ops mismatch between sefer and {arm}")
            if rec["checksum"] != checksum:
                fail(f"rep={rep}: checksum mismatch between sefer and {arm} (different workload/arm permutation?)")


def load_raw(path: str):
    records = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            rec = strict_json_loads(line, f"{path}:{lineno}")
            if not isinstance(rec, dict):
                fail(f"{path}:{lineno}: record is not a JSON object")
            records.append(rec)
    return records


def validate_file(path: str, scenario: str, kind: str, reps: int) -> None:
    validate_records(load_raw(path), scenario, kind, reps)
    print(f"p454 validation ok: {int(reps) * len(ARMS)} records, kind={kind} scenario={scenario}")


# --- paired statistics -----------------------------------------------------

def _betacf(a: float, b: float, x: float) -> float:
    tiny, eps = 1e-300, 3e-16
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                + a * math.log(x) + b * math.log(1.0 - x))
    front = math.exp(ln_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def _t_two_sided_p(t: float, df: int) -> float:
    return _betainc(df / 2.0, 0.5, df / (df + t * t))


def tcrit_975(df: int) -> float:
    if df < 1:
        fail(f"tcrit requires df >= 1, got {df}")
    lo, hi = 0.0, 1.0
    while _t_two_sided_p(hi, df) > 0.05:
        hi *= 2.0
        if hi > 1e9:
            fail(f"tcrit bisection failed for df={df}")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _t_two_sided_p(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _ratio_ci(by, reps: int, num: str, den: str, tcrit: float):
    logs = []
    for rep in range(1, reps + 1):
        a = by[(rep, num)]["ns_per_op"]
        b = by[(rep, den)]["ns_per_op"]
        if a <= 0 or b <= 0:
            fail(f"rep={rep}: non-positive ns_per_op for {num}/{den}")
        logs.append(math.log(a / b))
    mean = statistics.fmean(logs)
    half = tcrit * statistics.stdev(logs) / math.sqrt(reps)
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def reduce_records(records, scenario: str, kind: str, reps: int) -> str:
    validate_records(records, scenario, kind, reps)
    by = {(r["rep"], r["arm"]): r for r in records}
    tcrit = tcrit_975(reps - 1)
    criterion_scenario = (kind == "guard") or (scenario == "realloc_x2_warm")
    pairs = [
        ("sefer_rmmin1", "sefer", "primary" if criterion_scenario else "informational"),
        ("sefer_rmmin1", "mi", "context"),
        ("sefer", "mi", "context"),
    ]
    lines = [
        f"# P454 job summary: kind `{kind}` scenario `{scenario}` "
        f"({reps} paired repetitions, one fresh process per arm/sample)",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc` (not a direct "
        "handle call). Metric: root `ns_per_op` = wall_ns / ops. Paired per-rep "
        f"log-ratio geometric mean with Student-t 95% interval (df = {reps - 1}, "
        f"tcrit = {tcrit:.6f}).",
        "",
        "| ratio | role | point [95% interval] | owner criterion (upper <= 1.00) |",
        "|---|---|---:|---|",
    ]
    for num, den, role in pairs:
        point, low, high = _ratio_ci(by, reps, num, den, tcrit)
        if role == "primary":
            verdict = "yes" if high <= 1.00 else "no"
        else:
            verdict = "not an owner criterion"
        lines.append(
            f"| {num}/{den} | {role} | {point:.4f} [{low:.4f}; {high:.4f}] | {verdict} |"
        )

    def med_rss(arm: str) -> float:
        return statistics.median(by[(rep, arm)]["peak_rss"] for rep in range(1, reps + 1))

    sefer_rss = med_rss("sefer")
    lines += [
        "",
        "| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | "
        "dual-rule breach (ratio > 1.10 AND delta > 64 MiB) |",
        "|---|---:|---:|---:|---|",
    ]
    for arm in ARMS:
        rss = med_rss(arm)
        ratio = rss / sefer_rss
        delta_mib = (rss - sefer_rss) / MIB
        breach = "YES" if ratio > RSS_RATIO_RULE and delta_mib > RSS_DELTA_MIB else "no"
        lines.append(
            f"| {arm} | {rss / MIB:.1f} | {ratio:.4f} | {delta_mib:.1f} | {breach} |"
        )
    lines += [
        "",
        "Memory breach requires BOTH conditions (ratio > 1.10 and delta > 64 MiB vs "
        "sefer). Numbers and flags only; the owner decides.",
    ]
    return "\n".join(lines) + "\n"


def reduce_file(path: str, scenario: str, kind: str, reps: int) -> str:
    return reduce_records(load_raw(path), scenario, kind, reps)


# --- slot artifact naming/storage contract ---------------------------------

def check_slot_artifact_contract(slot_path=None) -> None:
    """Fail-closed emulator of the timing/guard upload-artifact contract.

    Reads `p454_slot.yml` adjacent to `__file__` (or `slot_path`) using the
    exact current YAML encoding: each of the `p454-timing` and `p454-guard`
    `actions/upload-artifact` steps must have exactly one `name:` line that
    includes the scenario expression, `${{ github.run_id }}`, and
    `${{ github.run_attempt }}`, and exactly one `path: |` list that includes
    each of `bin/sefer`, `bin/sefer_rmmin1`, and `bin/mimalloc` under the
    matching `target/p454-<kind>-${{ matrix.scenario }}/` prefix.  Missing or
    duplicate contract entries fail closed.
    """
    if slot_path is None:
        slot_path = Path(__file__).resolve().with_name("p454_slot.yml")
    else:
        slot_path = Path(slot_path)
    try:
        lines = slot_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        fail(f"slot artifact contract: cannot read {slot_path}: {exc}")

    expected_jobs = {"p454-timing": "timing", "p454-guard": "guard"}
    scenario_expr = "${{ matrix.scenario }}"
    run_id_expr = "${{ github.run_id }}"
    run_attempt_expr = "${{ github.run_attempt }}"
    executables = ("sefer", "sefer_rmmin1", "mimalloc")

    uploads = []
    job = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("  ") and not line.startswith("   ") and line.endswith(":"):
            job = line[2:-1]
        if line.startswith("        uses: actions/upload-artifact@"):
            lineno = i + 1
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                if nxt.strip() and nxt_indent <= 6:
                    break
                j += 1
            uploads.append((job, lineno, lines[i:j]))
            i = j
            continue
        i += 1

    if not uploads:
        fail(f"slot artifact contract: missing upload-artifact blocks in {slot_path}")
    by_job = {}
    for job, lineno, block in uploads:
        if job not in expected_jobs:
            fail(
                f"slot artifact contract: unexpected upload-artifact block at "
                f"{slot_path}:{lineno} (job {job!r})"
            )
        if job in by_job:
            fail(
                f"slot artifact contract: duplicate upload-artifact block in job "
                f"{job} at {slot_path}:{lineno}"
            )
        by_job[job] = (lineno, block)
    for job in expected_jobs:
        if job not in by_job:
            fail(f"slot artifact contract: missing upload-artifact block in job {job}")

    for job, kind in expected_jobs.items():
        lineno, block = by_job[job]
        with_lines = [k for k, line in enumerate(block) if line == "        with:"]
        if len(with_lines) != 1:
            fail(
                f"slot artifact contract: {job} upload at {slot_path}:{lineno} "
                f"must have exactly one 'with:' line, got {len(with_lines)}"
            )
        name_lines = [k for k, line in enumerate(block)
                      if line.startswith("          name:")]
        path_lines = [k for k, line in enumerate(block)
                      if line.startswith("          path:")]
        if len(name_lines) != 1:
            fail(
                f"slot artifact contract: {job} upload at {slot_path}:{lineno} "
                f"must have exactly one artifact name: line, got {len(name_lines)}"
            )
        if len(path_lines) != 1:
            fail(
                f"slot artifact contract: {job} upload at {slot_path}:{lineno} "
                f"must have exactly one artifact path: line, got {len(path_lines)}"
            )

        artifact_name = block[name_lines[0]][len("          name:"):].strip()
        if not artifact_name:
            fail(f"slot artifact contract: {job} has an empty artifact name")
        for label, token in (
            ("scenario", scenario_expr),
            ("run_id", run_id_expr),
            ("run_attempt", run_attempt_expr),
        ):
            count = artifact_name.count(token)
            if count == 0:
                fail(
                    f"slot artifact contract: {job} artifact name {artifact_name!r} "
                    f"is missing {label} token {token}"
                )
            if count != 1:
                fail(
                    f"slot artifact contract: {job} artifact name {artifact_name!r} "
                    f"has duplicate {label} token {token}"
                )

        path_line = block[path_lines[0]].strip()
        if path_line != "path: |":
            fail(
                f"slot artifact contract: {job} upload at {slot_path}:{lineno} "
                f"must use the exact block scalar 'path: |', got {path_line!r}"
            )
        entries = []
        k = path_lines[0] + 1
        while k < len(block):
            entry_line = block[k]
            if entry_line.strip():
                indent = len(entry_line) - len(entry_line.lstrip(" "))
                if indent <= 10:
                    break
                if indent != 12:
                    fail(
                        f"slot artifact contract: {job} path list at "
                        f"{slot_path}:{lineno} has unexpected indentation"
                    )
                entries.append(entry_line.strip())
            k += 1

        for exe in executables:
            expected = f"target/p454-{kind}-{scenario_expr}/bin/{exe}"
            count = entries.count(expected)
            if count == 0:
                fail(
                    f"slot artifact contract: {job} path list is missing "
                    f"executable {expected}"
                )
            if count != 1:
                fail(
                    f"slot artifact contract: {job} path list has duplicate "
                    f"executable {expected} ({count} occurrences)"
                )
            related = [
                entry for entry in entries
                if entry == f"bin/{exe}" or entry.endswith(f"/bin/{exe}")
            ]
            if len(related) != 1:
                fail(
                    f"slot artifact contract: {job} path list has duplicate or "
                    f"ambiguous bin/{exe} entries: {related!r}"
                )


# --- selftest --------------------------------------------------------------

def _synthetic_records(scenario: str, reps: int):
    pid = 10_000
    records = []
    for rep in range(1, reps + 1):
        seed = 1000 + rep
        checksum = 900_000 + rep
        if scenario in X2_SCENARIOS:
            ops = 18
        elif scenario == "realloc_x1p25":
            ops = 34
        else:
            ops = 1000
        for arm in ARMS:
            pid += 1
            binary, allocator = ARM_META[arm]
            base_factor = {
                "sefer": 1.00,
                "sefer_rmmin1": 0.55 if scenario in X2_SCENARIOS else 0.99,
                "mi": 1.11 if scenario in X2_SCENARIOS else 1.02,
            }[arm]
            variation = 1.0 + 0.002 * ((rep % 7) - 3)
            ns_per_op = 1000.0 * base_factor * variation
            wall_ns = max(1, int(round(ns_per_op * ops)))
            ns_per_op = wall_ns / ops
            peak_rss = {
                "sefer": 5_000_000,
                "sefer_rmmin1": 7_000_000,
                "mi": 20_000_000,
            }[arm] + rep * 64
            if arm == "mi":
                config = {
                    "applicable": False,
                    "knob": None,
                    "requested_realloc_min_bytes": None,
                    "configured_at": None,
                    "requested": None,
                    "resolved": None,
                    "process": None,
                    "config_conflicts_delta": None,
                    "tuple_conflicts_delta": None,
                    "requested_source": None,
                    "resolved_source": None,
                    "process_source": None,
                }
                path_oracle = {
                    "observer_name": None,
                    "observer_present": False,
                    "observer_count": None,
                    "advice_applicable": False,
                }
                counters = {key: None for key in COUNTER_KEYS}
                counters.update({
                    "scope": SCOPE,
                    "instrumentation": MI_INSTRUMENTATION,
                })
                root_attempts = None
                root_applicable = False
            else:
                knob = REALLOC_MIN_BYTES if arm == "sefer_rmmin1" else None
                expected_tuple = _tuple_expected(arm, "linux", knob)
                config = {
                    "applicable": True,
                    "knob": "huge_page_realloc_min_bytes",
                    "requested_realloc_min_bytes": knob,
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
                if arm == "sefer":
                    # Both Sefer arms have the bench-internals observer
                    # present and report a numeric delta; plain sefer has no
                    # asserted value (0 is a realistic sample, not a rule).
                    path_oracle = {
                        "observer_name": OBSERVER_NAME,
                        "observer_present": True,
                        "observer_count": 0,
                        "advice_applicable": False,
                    }
                    root_attempts = 0
                    root_applicable = False
                else:
                    attempts = 1 if scenario in X2_SCENARIOS else 0
                    applicable = scenario in X2_SCENARIOS
                    path_oracle = {
                        "observer_name": OBSERVER_NAME,
                        "observer_present": True,
                        "observer_count": attempts,
                        "advice_applicable": applicable,
                    }
                    root_attempts = attempts
                    root_applicable = applicable
                if scenario in X2_SCENARIOS:
                    values = (16, 3, 11, 2, 0, 2359232, 13, 0)
                elif scenario == "realloc_x1p25":
                    values = (32, 0, 32, 0, 0, 384352, 32, 0)
                else:
                    values = (0, 0, 0, 0, 0, 0, 0, 0)
                counters = dict(zip(COUNTER_KEYS, values))
                counters.update({
                    "scope": SCOPE,
                    "instrumentation": SEFER_INSTRUMENTATION,
                })
            records.append({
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
                "ns_per_op": round(ns_per_op, 6),
                "peak_rss": peak_rss,
                "end_rss": peak_rss - 1024,
                "checksum": checksum,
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
                "realloc_advice_attempts": root_attempts,
                "realloc_advice_applicable": root_applicable,
            })
    return records


def selftest() -> None:
    failures = []
    passed = []

    def check(name, fn):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: {exc}")
        else:
            passed.append(name)

    def expect_fail(name, records, scenario, kind, reps):
        try:
            validate_records(records, scenario, kind, reps)
        except Fail:
            return
        fail(f"{name}: validator accepted an invalid fixture")

    def positive_strict_json_parser():
        obj = strict_json_loads(
            '{"scale": 1.0, "wall_ns": 18000, "ns_per_op": 1000.5, "x": null}',
            "selftest",
        )
        if obj != {"scale": 1.0, "wall_ns": 18000, "ns_per_op": 1000.5, "x": None}:
            fail("strict_json_loads returned unexpected object")

    def json_rejects_nonfinite_literal(token: str):
        text = '{"ns_per_op":' + token + "}"
        try:
            strict_json_loads(text, "selftest")
        except Fail:
            return
        fail(f"strict_json_loads accepted non-finite JSON literal {token}")

    def timed_field_rejected(field: str, value):
        records = _synthetic_records("realloc_x2_warm", 80)
        records[0][field] = value
        expect_fail(f"{field}={value!r}", records, "realloc_x2_warm", "timing", 80)

    def wall_ns_ops_overflow_rejected():
        records = _synthetic_records("realloc_x2_warm", 80)
        records[0]["wall_ns"] = 10 ** 400
        expect_fail("wall_ns/ops overflow", records, "realloc_x2_warm", "timing", 80)

    def positive_timing_warm():
        records = _synthetic_records("realloc_x2_warm", 80)
        validate_records(records, "realloc_x2_warm", "timing", 80)
        text = reduce_records(records, "realloc_x2_warm", "timing", 80)
        if "# P454 job summary" not in text or "sefer_rmmin1/sefer" not in text:
            fail("reduced summary shape")

    def positive_timing_x1p25():
        records = _synthetic_records("realloc_x1p25", 80)
        validate_records(records, "realloc_x1p25", "timing", 80)
        text = reduce_records(records, "realloc_x1p25", "timing", 80)
        if "not an owner criterion" not in text:
            fail("x1p25 informational role missing")

    def positive_guard_phase():
        records = _synthetic_records("phase", 80)
        validate_records(records, "phase", "guard", 80)
        text = reduce_records(records, "phase", "guard", 80)
        if "# P454 job summary" not in text or "sefer_rmmin1/sefer" not in text:
            fail("guard summary shape")

    def missing_activation():
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer_rmmin1":
                rec["path_oracle"]["observer_count"] = 0
                rec["realloc_advice_attempts"] = 0
                break
        expect_fail("missing_activation", records, "realloc_x2_warm", "timing", 80)

    def missing_activation_null():
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer_rmmin1":
                rec["path_oracle"]["observer_count"] = None
                rec["realloc_advice_attempts"] = None
                break
        expect_fail("missing_activation_null", records, "realloc_x2_warm", "timing", 80)

    def config_conflict():
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer":
                rec["config"]["config_conflicts_delta"] = 1
                break
        expect_fail("config_conflict", records, "realloc_x2_warm", "timing", 80)

    def config_requested_mismatch():
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer_rmmin1":
                rec["config"]["requested"]["huge_page_realloc_min_bytes"] = None
                break
        expect_fail("config_requested_mismatch", records, "realloc_x2_warm", "timing", 80)

    def permuted_arm():
        records = _synthetic_records("realloc_x2_warm", 80)
        sefer = next(r for r in records if r["arm"] == "sefer")
        mi = next(r for r in records if r["arm"] == "mi")
        sefer["arm"], mi["arm"] = mi["arm"], sefer["arm"]
        expect_fail("permuted_arm", records, "realloc_x2_warm", "timing", 80)

    def truncated_series():
        records = _synthetic_records("phase", 80)
        expect_fail("truncated_series", records[:-1], "phase", "guard", 80)

    def plain_sefer_observer_numeric_any_value():
        # Positive control: plain sefer reports a numeric observer delta and
        # no workload-specific value oracle is imposed (0 and nonzero both
        # validate).
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer":
                rec["path_oracle"]["observer_count"] = 7
                rec["realloc_advice_attempts"] = 7
                break
        validate_records(records, "realloc_x2_warm", "timing", 80)

    def plain_sefer_missing_observer():
        records = _synthetic_records("realloc_x2_warm", 80)
        for rec in records:
            if rec["arm"] == "sefer":
                rec["path_oracle"]["observer_name"] = None
                rec["path_oracle"]["observer_present"] = False
                rec["path_oracle"]["observer_count"] = None
                rec["realloc_advice_attempts"] = None
                break
        expect_fail("plain_sefer_missing_observer", records, "realloc_x2_warm", "timing", 80)

    def x1p25_advice_nonzero():
        records = _synthetic_records("realloc_x1p25", 80)
        for rec in records:
            if rec["arm"] == "sefer_rmmin1":
                rec["path_oracle"]["observer_count"] = 1
                rec["realloc_advice_attempts"] = 1
                break
        expect_fail("x1p25_advice_nonzero", records, "realloc_x1p25", "timing", 80)

    def slot_artifact_contract():
        check_slot_artifact_contract()

    check("positive slot artifact naming/storage contract", slot_artifact_contract)
    check("positive strict JSON parser (finite numbers)", positive_strict_json_parser)
    check("negative JSON literal NaN", lambda: json_rejects_nonfinite_literal("NaN"))
    check("negative JSON literal Infinity", lambda: json_rejects_nonfinite_literal("Infinity"))
    check("negative JSON literal -Infinity", lambda: json_rejects_nonfinite_literal("-Infinity"))
    for _field in ("ns_per_op", "scale", "wall_ns"):
        for _label, _value in (("NaN", float("nan")), ("Infinity", float("inf"))):
            check(
                f"negative timed field {_field}={_label}",
                lambda f=_field, v=_value: timed_field_rejected(f, v),
            )
    check("negative wall_ns/ops non-finite overflow", wall_ns_ops_overflow_rejected)
    check("positive timing warm x2", positive_timing_warm)
    check("positive timing x1p25", positive_timing_x1p25)
    check("positive guard phase", positive_guard_phase)
    check("positive plain sefer numeric observer (unconstrained value)",
          plain_sefer_observer_numeric_any_value)
    check("negative missing activation (0)", missing_activation)
    check("negative missing activation (null)", missing_activation_null)
    check("negative config conflict", config_conflict)
    check("negative config requested mismatch", config_requested_mismatch)
    check("negative permuted arm", permuted_arm)
    check("negative truncated series", truncated_series)
    check("negative plain sefer missing observer", plain_sefer_missing_observer)
    check("negative x1p25 nonzero advice", x1p25_advice_nonzero)

    if failures:
        for item in failures:
            print(f"FAIL: {item}")
        raise SystemExit(1)
    print(f"p454 selftest ok: {len(passed)} checks passed")
    for name in passed:
        print(f"  ok: {name}")


def _usage() -> None:
    print(
        "usage: p454_slot_tools.py --selftest | "
        "validate RAW.jsonl SCENARIO KIND REPS | "
        "reduce RAW.jsonl SCENARIO KIND REPS",
        file=sys.stderr,
    )
    raise SystemExit(2)


def main(argv) -> int:
    if not argv or argv[0] in ("--selftest", "selftest"):
        selftest()
        return 0
    cmd = argv[0]
    if cmd in ("validate", "reduce"):
        if len(argv) != 5:
            _usage()
        raw, scenario, kind, reps_s = argv[1:]
        try:
            reps = int(reps_s)
        except ValueError:
            fail(f"REPS must be an integer, got {reps_s!r}")
        try:
            if cmd == "validate":
                validate_file(raw, scenario, kind, reps)
            else:
                sys.stdout.write(reduce_file(raw, scenario, kind, reps))
        except Fail as exc:
            print(f"p454 {cmd}: {exc}", file=sys.stderr)
            return 1
        return 0
    _usage()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
