#!/usr/bin/env python3
"""P609 installed-`#[global_allocator]` slot validator / reducer / selftest.

Task #516; design `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`;
slot `docs/perf/p609/p609_slot.yml` (manual-dispatch only). Standard library
only; no cargo, no measurements, no network. Run with `python -B -I -X utf8`.

REUSED FROM THE FROZEN P454 TOOLING (imported, never copied): this module
imports `docs/perf/p454/p454_slot_tools.py` and re-uses its strict JSON
parser, key-set helpers, finite-number guards, Student-t machinery and paired
ratio interval (`strict_json_loads`, `Fail`, `fail`, `_is_int`, `_is_num`,
`_is_finite_num`, `_keys_exact`, `tcrit_975`, `_ratio_ci`, plus the schema
constants of the frozen `mi` judge). The only local numeric port is the
workload/size-class DERIVATION: `chain_steps` re-runs the frozen
`examples/p454_global_allocator_shared/workload.rs` `chain_sizes` algorithm
and `size_class_table` re-runs `crates/primitives/size-classes`
`build_table` for the slot's exact build (49-entry table, no
`medium-classes`), so O3's expected counts are DERIVED, never hardcoded.

Subcommands:
  validate RAW.jsonl SCENARIO KIND REPS
      Fail-closed validation of ONE job's raw record series (4 arms x REPS).
      Arms: sefer, sefer_rmmin1, sefer_hpbmin1 (p609 schema, one fresh
      process each) and mi (the FROZEN p454 mimalloc binary, p454 schema).
      Checks: exact rep x arm grid, unique pids, seed == rep * 7 + 3,
      per-arm schema identity, R26-4 config evidence for every Sefer arm
      (O1: independently expected requested tuple == dbg_resolved_thp_tuple
      == ThpRuntime::current, zero conflict deltas; sefer_hpbmin1 resolved
      min_bytes == 1048576 with huge_page_realloc_min_bytes == None), O2
      rmmin1 activation (> 0 advice attempts on the x2 chains, == 0 on
      x1p25), O3 path census (realloc_calls == the DERIVED step count of the
      scenario's chain; realloc_inplace + move_dest_large_realloc_move ==
      the DERIVED Large-step count; move-destination identity), the
      `anon_huge_pages_kib` coverage-proxy field (integer >= 0 on Linux,
      JSON null on non-Linux, never fabricated) and deterministic same-rep
      seed/ops/checksum pairing across all four arms.
  reduce RAW.jsonl SCENARIO KIND REPS [COLD_CENSUS_MEDIAN]
      Validate, then print the paired geometric-mean log-ratio 95%
      Student-t interval table (root ns_per_op), median peak-RSS and
      AnonHugePages tables, per-arm ReallocMove fresh-advice census medians,
      and the preregistered C1-C5 decision table (frozen thresholds; priority
      C1 > C2 > C3 > C4 > C5 residual; criteria are evaluated on the
      realloc_x2_warm job only). COLD_CENSUS_MEDIAN (optional, number) is
      the plain-sefer advice-attempt median of the realloc_x2_cold job and
      enables the C2 readout.
  identity DIR
      Post-dispatch VOID oracle over the job's uploaded artifact directory:
      `bin.sha256` must list exactly the four binaries, `machine.txt` must
      carry the build string, git HEAD, Cargo.lock sha256 and THP state.
  gen-fixtures OUTDIR
      Write the synthetic selftest fixtures (pass.jsonl / void.jsonl) into
      OUTDIR. NEVER point this at a real results directory.
  --selftest
      Synthetic positive/negative fixtures in memory plus the committed
      `fixtures/` files; touches no repository result file and runs no
      binary.

Every deviation exits non-zero. Nothing here fabricates a missing value.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent / "p454"))
import p454_slot_tools as p454  # noqa: E402  (frozen P454 tooling, imported)

Fail = p454.Fail
fail = p454.fail
_is_int = p454._is_int
_is_num = p454._is_num
_is_finite_num = p454._is_finite_num
_keys_exact = p454._keys_exact
strict_json_loads = p454.strict_json_loads
tcrit_975 = p454.tcrit_975
_ratio_ci = p454._ratio_ci

SCHEMA = "p609-global-allocator-record"
SCHEMA_P454 = p454.SCHEMA
SCHEMA_VERSION = 1
ENTRYPOINT = p454.ENTRYPOINT
ARMS = ("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mi")
SEFER_ARMS = ("sefer", "sefer_rmmin1", "sefer_hpbmin1")
TIMING_SCENARIOS = ("realloc_x2_warm", "realloc_x2_cold", "realloc_x1p25")
X2_SCENARIOS = p454.X2_SCENARIOS
PRIMARY_SCENARIO = "realloc_x2_warm"
MIB = 1 << 20
REALLOC_MIN_BYTES = MIB
DEFAULT_MIN_BYTES = 8 * MIB
OBSERVER_NAME = p454.OBSERVER_NAME
SCOPE = p454.SCOPE
SEFER_INSTRUMENTATION = p454.SEFER_INSTRUMENTATION
MI_INSTRUMENTATION = p454.MI_INSTRUMENTATION
CONFIGURED_AT = p454.CONFIGURED_AT
COUNTER_KEYS = p454.COUNTER_KEYS
COUNTER_OBJ_KEYS = p454.COUNTER_OBJ_KEYS
PROCESS_KEYS = p454.PROCESS_KEYS
RSS_RATIO_RULE = 1.10
RSS_DELTA_MIB = 64.0

ARM_META = {
    "sefer": ("p609_global_allocator_sefer", "SeferAlloc"),
    "sefer_rmmin1": ("p609_global_allocator_sefer_rmmin1", "SeferAlloc"),
    "sefer_hpbmin1": ("p609_global_allocator_sefer_hpbmin1", "SeferAlloc"),
    "mi": ("p454_global_allocator_mimalloc", "mimalloc::MiMalloc"),
}

TOP_KEYS = p454.TOP_KEYS | {"anon_huge_pages_kib"}
CONFIG_KEYS = p454.CONFIG_KEYS | {"requested_min_bytes"}
TUPLE_KEYS = p454.TUPLE_KEYS
PATH_KEYS = p454.PATH_KEYS

# --- frozen preregistered decision thresholds (design, BEFORE any data) -----
C1_UPPER_MAX = 0.60            # hpbmin1/sefer warm upper CI
C3_INPLACE_ZERO_SHARE = 0.95   # share of warm sefer reps with inplace == 0
C4_CENSUS_MIN = 1              # median warm sefer fresh-advice attempts > 1

# --- derived step counts (ported algorithms; NEVER hardcoded) ---------------


def chain_steps(start, num, den, target, max_steps):
    """Re-run the frozen workload `chain_sizes` algorithm (workload.rs:153-180).

    Returns (sizes, n): the grown chain and the number of realloc steps the
    scenario's timed window performs.
    """
    align = 8
    sizes = []
    cur = start
    n = 0
    for _ in range(max_steps):
        if cur >= target:
            break
        nxt = -(-(cur * num) // den)
        nxt = -(-nxt // align) * align
        if nxt <= cur:
            nxt = cur + align
        sizes.append(nxt)
        cur = nxt
        n += 1
    return sizes, n


SCENARIO_CHAIN = {
    # (start, num, den, target, max_steps) -- verbatim from workload.rs
    # run_timed (workload.rs:368-379) / Scenario constants (workload.rs:44-45).
    "realloc_x2_cold": (64, 2, 1, 4 * MIB, 16),
    "realloc_x2_warm": (64, 2, 1, 4 * MIB, 16),
    "realloc_x1p25": (64, 5, 4, MIB, 32),
}

SCENARIO_OPS = {"realloc_x2_cold": 18, "realloc_x2_warm": 18,
                "realloc_x1p25": 34}


def n_steps(scenario: str) -> int:
    return chain_steps(*SCENARIO_CHAIN[scenario])[1]


def size_class_table():
    """Re-run `build_table` (crates/primitives/size-classes/src/lib.rs:250)
    for the slot's exact build: MIN_BLOCK 16, growth (5, 4), GEO_COUNT 40,
    the nine non-medium EXTRAS (size_classes.rs:136-137; the slot builds
    `production internals bench-internals`, and `medium-classes` is NOT part
    of `production`, Cargo.toml:561). Returns the merged table.
    """
    min_block, (num, den), geo_count = 16, (5, 4), 40
    extras = [256, 512, 1024, 2048, 4096, 6144, 8192, 12288, 16384]
    mask = min_block - 1
    out = []
    gi = ei = 0
    cur = min_block
    while gi < geo_count or ei < len(extras):
        if gi >= geo_count:
            take_geo = False
        elif ei >= len(extras):
            take_geo = True
        else:
            take_geo = cur < extras[ei]
        if take_geo:
            out.append(cur)
            gi += 1
            if gi < geo_count:
                scaled = -(-(cur * num) // den)
                nxt = (scaled + mask) & ~mask
                if nxt <= cur:
                    nxt = cur + min_block
                cur = nxt
        else:
            out.append(extras[ei])
            ei += 1
    for i in range(1, len(out)):
        if out[i] <= out[i - 1]:
            fail(f"size_class_table: merged table not increasing at {i}")
    if len(out) != geo_count + len(extras):
        fail("size_class_table: wrong table length")
    return out


SMALL_MAX = size_class_table()[-1]


def n_large_steps(scenario: str) -> int:
    """Steps whose destination classifies Large under
    `SizeClasses::class_for` (size_classes.rs:368-381): with the workload's
    alignment 8 <= MIN_BLOCK, `class_for` returns a small class exactly when
    `size <= SMALL_MAX`, and `None` (the Large path) otherwise. This is the
    design's O3 predicate, evaluated from the derived chain, never from a
    memorised count.
    """
    sizes, _ = chain_steps(*SCENARIO_CHAIN[scenario])
    return sum(1 for size in sizes if size > SMALL_MAX)


# --- expected R26-4 tuples ---------------------------------------------------

def _tuple_expected(min_bytes: int, knob):
    mode = "Always"
    return {
        "mode": mode,
        "min_bytes": min_bytes,
        "budget_bytes": 0,
        "gradient": "CAUTIOUS",
        "extent": "PayloadPrefix",
        "origins": "Both",
        "huge_page_realloc_min_bytes": knob,
    }


ARM_TUPLE = {
    "sefer": (DEFAULT_MIN_BYTES, None),
    "sefer_rmmin1": (DEFAULT_MIN_BYTES, REALLOC_MIN_BYTES),
    "sefer_hpbmin1": (REALLOC_MIN_BYTES, None),
}
ARM_KNOB = {
    "sefer": "huge_page_realloc_min_bytes",
    "sefer_rmmin1": "huge_page_realloc_min_bytes",
    "sefer_hpbmin1": "huge_page_block_min_bytes",
}


def _check_config(rec, arm: str, pid_label: str) -> None:
    """O1 (R26-4): requested == resolved == process, zero conflicts; the
    hpbmin1 resolved tuple must carry min_bytes == 1048576 and
    huge_page_realloc_min_bytes == None (design O1)."""
    process = rec["process"]
    cfg = rec["config"]
    _keys_exact(cfg, CONFIG_KEYS, f"{pid_label}: config")
    expected_knob, expected_min = ARM_TUPLE[arm][1], ARM_TUPLE[arm][0]
    if cfg["knob"] != ARM_KNOB[arm]:
        fail(f"{pid_label}: config.knob must name {ARM_KNOB[arm]}")
    if cfg["requested_realloc_min_bytes"] != expected_knob:
        fail(f"{pid_label}: config.requested_realloc_min_bytes mismatch")
    if cfg["requested_min_bytes"] != expected_min:
        fail(f"{pid_label}: config.requested_min_bytes mismatch")
    if cfg["configured_at"] != CONFIGURED_AT:
        fail(f"{pid_label}: config.configured_at must be {CONFIGURED_AT!r}")
    if cfg["requested_source"] != "independent_expected_tuple_literal":
        fail(f"{pid_label}: config.requested_source mismatch")
    if cfg["resolved_source"] != "LargeCacheConfig::dbg_resolved_thp_tuple":
        fail(f"{pid_label}: config.resolved_source mismatch")
    if cfg["process_source"] != "ThpRuntime::current":
        fail(f"{pid_label}: config.process_source mismatch")
    expected = _tuple_expected(*ARM_TUPLE[arm])
    for field in ("requested", "resolved", "process"):
        tuple_obj = cfg[field]
        _keys_exact(tuple_obj, TUPLE_KEYS, f"{pid_label}: config.{field}")
        if tuple_obj != expected:
            fail(
                f"{pid_label}: config.{field} tuple {tuple_obj!r} disagrees "
                f"with the independently expected tuple {expected!r}"
            )
    for key in ("config_conflicts_delta", "tuple_conflicts_delta"):
        val = cfg[key]
        if not _is_int(val) or val != 0:
            fail(f"{pid_label}: config.{key} must be integer 0, got {val!r}")


def _check_anon(rec, arm: str, pid_label: str) -> None:
    """`anon_huge_pages_kib` (delta (c)): integer >= 0 on Linux, JSON null on
    non-Linux -- never a fabricated zero, never missing on Linux."""
    val = rec["anon_huge_pages_kib"]
    if rec["process"]["os"] == "linux":
        if not _is_int(val) or val < 0:
            fail(
                f"{pid_label}: anon_huge_pages_kib must be a nonnegative "
                f"integer on linux, got {val!r}"
            )
    elif val is not None:
        fail(f"{pid_label}: anon_huge_pages_kib must be null off linux, got {val!r}")


def _check_o3(rec, arm: str, scenario: str, pid_label: str) -> None:
    """O3 path census per rep (design): the counters were checked for shape
    by p454._check_counters; assert the derived equalities."""
    counters = rec["realloc_counters"]
    expected_calls = n_steps(scenario)
    expected_large = n_large_steps(scenario)
    if counters["realloc_calls"] != expected_calls:
        fail(
            f"{pid_label}: O3 census: realloc_calls {counters['realloc_calls']} "
            f"!= derived chain steps {expected_calls} for {scenario}"
        )
    grew_large = (counters["realloc_inplace"]
                  + counters["realloc_move_dest_large_realloc_move"])
    if grew_large != expected_large:
        fail(
            f"{pid_label}: O3 census: inplace + move_dest_large_realloc_move "
            f"{grew_large} != derived Large-step count {expected_large} "
            f"(SMALL_MAX={SMALL_MAX})"
        )
    moved = (counters["realloc_move_dest_small"]
             + counters["realloc_move_dest_large_realloc_move"]
             + counters["realloc_move_dest_large_alloc"])
    if moved != counters["realloc_calls"] - counters["realloc_inplace"]:
        fail(
            f"{pid_label}: O3 census: move destinations {moved} != "
            f"calls - inplace {counters['realloc_calls'] - counters['realloc_inplace']}"
        )


def _validate_record(rec, scenario: str, reps: int, seen: dict, pids: set) -> None:
    schema = rec.get("schema")
    if "rep" not in rec:
        fail("record missing injected rep field")
    rep = rec["rep"]
    if not _is_int(rep) or not 1 <= rep <= reps:
        fail(f"bad rep field: {rep!r}")
    arm = rec.get("arm")
    if arm not in ARMS:
        fail(f"bad arm field: {arm!r}")
    expected_binary, expected_allocator = ARM_META[arm]
    if schema == SCHEMA:
        if arm not in SEFER_ARMS:
            fail(f"rep={rep}: p609 schema is only valid for Sefer arms, got arm={arm}")
    elif schema == SCHEMA_P454:
        if arm != "mi":
            fail(
                f"rep={rep} arm={arm}: record carries the frozen p454 mi schema; "
                "Sefer arms must use the p609 judge binary"
            )
    else:
        fail(f"rep={rep}: unknown record schema {schema!r}")
    if rec["schema_version"] != SCHEMA_VERSION:
        fail(f"rep={rep} arm={arm}: schema_version mismatch")
    if rec["entrypoint"] != ENTRYPOINT:
        fail(f"rep={rep} arm={arm}: entrypoint must be {ENTRYPOINT!r}")
    key = (rep, arm)
    if key in seen:
        fail(f"duplicate record rep={rep} arm={arm}")
    if rec["scenario"] != scenario:
        fail(f"rep={rep} arm={arm}: scenario {rec['scenario']!r} != {scenario!r}")
    if rec["binary"] != expected_binary or rec["global_allocator"] != expected_allocator:
        fail(f"rep={rep} arm={arm}: binary/allocator identity disagrees with arm (permuted arm?)")
    seed = rec["seed"]
    if not _is_int(seed) or seed <= 0:
        fail(f"rep={rep} arm={arm}: seed must be a positive integer")
    if seed != rep * 7 + 3:
        fail(f"rep={rep} arm={arm}: seed must equal rep * 7 + 3, got {seed}")
    scale = rec["scale"]
    if not _is_finite_num(scale) or scale != 1.0:
        fail(f"rep={rep} arm={arm}: scale must be 1.0, got {scale!r}")
    ops = rec["ops"]
    if not _is_int(ops) or ops != SCENARIO_OPS[scenario]:
        fail(f"rep={rep} arm={arm}: ops must be {SCENARIO_OPS[scenario]} for {scenario}, got {ops!r}")
    wall_ns = rec["wall_ns"]
    ns_per_op = rec["ns_per_op"]
    if not _is_int(wall_ns) or wall_ns <= 0:
        fail(f"rep={rep} arm={arm}: wall_ns must be a positive integer, got {wall_ns!r}")
    if not _is_finite_num(ns_per_op) or ns_per_op <= 0:
        fail(f"rep={rep} arm={arm}: ns_per_op must be finite positive, got {ns_per_op!r}")
    implied = wall_ns / ops
    if not math.isfinite(implied) or implied <= 0:
        fail(f"rep={rep} arm={arm}: wall_ns/ops must be finite positive")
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
        fail(f"{pid_label}: process.isolation must be 'one_arm_per_process'")
    if process["binary"] != expected_binary or process["global_allocator"] != expected_allocator:
        fail(f"{pid_label}: process identity disagrees with arm (permuted arm?)")

    if arm == "mi":
        # The frozen P454 mi record: reuse the frozen mi checks verbatim.
        p454._check_config(rec, "mi", pid_label)
        p454._check_path_oracle(rec, "mi", scenario, pid_label)
        p454._check_counters(rec, "mi", scenario, pid_label)
    else:
        _check_config(rec, arm, pid_label)
        # O2 is rmmin1-specific; hpbmin1 behaves like plain sefer (numeric,
        # unconstrained): reuse the frozen per-arm oracle with the mapped arm.
        mapped = "sefer_rmmin1" if arm == "sefer_rmmin1" else "sefer"
        p454._check_path_oracle(rec, mapped, scenario, pid_label)
        p454._check_counters(rec, "sefer", scenario, pid_label)
        _check_anon(rec, arm, pid_label)
        _check_o3(rec, arm, scenario, pid_label)
    seen[key] = rec


def validate_records(records, scenario: str, kind: str, reps: int) -> None:
    if kind != "timing":
        fail(f"unknown kind {kind!r}: the P609 slot runs only timing jobs")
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
        if not isinstance(rec, dict):
            fail("record is not a JSON object")
        _validate_record(rec, scenario, reps, seen, pids)
    for rep in range(1, reps + 1):
        seed = seen[(rep, "sefer")]["seed"]
        ops = seen[(rep, "sefer")]["ops"]
        checksum = seen[(rep, "sefer")]["checksum"]
        for arm in ARMS:
            rec = seen[(rep, arm)]
            if rec["seed"] != seed or rec["ops"] != ops or rec["checksum"] != checksum:
                fail(f"rep={rep}: seed/ops/checksum mismatch between sefer and {arm}")


def load_raw(path: str):
    records = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                pass
            else:
                rec = strict_json_loads(line, f"{path}:{lineno}")
                if not isinstance(rec, dict):
                    fail(f"{path}:{lineno}: record is not a JSON object")
                records.append(rec)
    return records


def validate_file(path: str, scenario: str, kind: str, reps: int) -> None:
    validate_records(load_raw(path), scenario, kind, reps)
    print(f"p609 validation ok: {int(reps) * len(ARMS)} records, kind={kind} scenario={scenario}")


# --- preregistered decision criteria (C1-C5; frozen BEFORE any data) --------


def _median(values):
    return statistics.median(values)


def _census_median(by, reps: int, arm: str):
    return _median(by[(rep, arm)]["path_oracle"]["observer_count"]
                   for rep in range(1, reps + 1))


def _ahp_median(by, reps: int, arm: str):
    return _median(by[(rep, arm)]["anon_huge_pages_kib"]
                   for rep in range(1, reps + 1))


def _decision_table(by, reps: int, tcrit: float, scenario: str,
                    cold_census_median) -> list:
    """Evaluate C1-C5 (design thresholds, frozen). Returns report lines."""
    header = [
        "",
        "## Preregistered decision criteria (C1-C5; design thresholds)",
        "",
    ]
    if scenario != PRIMARY_SCENARIO:
        return header + [
            f"scenario `{scenario}` is a control job: the criteria are "
            f"evaluated on `{PRIMARY_SCENARIO}` only. Control-job context:",
            f"- median sefer fresh-advice census: "
            f"{_census_median(by, reps, 'sefer')} (feeds C2 of the "
            f"{PRIMARY_SCENARIO} job via the reduce argument)",
        ]
    point_hs, _, high_hs = _ratio_ci(by, reps, "sefer_hpbmin1", "sefer", tcrit)
    point_hr, low_hr, high_hr = _ratio_ci(by, reps, "sefer_hpbmin1",
                                          "sefer_rmmin1", tcrit)
    point_sr, low_sr, _ = _ratio_ci(by, reps, "sefer", "sefer_rmmin1", tcrit)
    census_sefer = _census_median(by, reps, "sefer")
    inplace_zero_share = statistics.fmean(
        1.0 if by[(rep, "sefer")]["realloc_counters"]["realloc_inplace"] == 0 else 0.0
        for rep in range(1, reps + 1)
    )
    ahp_sefer = _ahp_median(by, reps, "sefer")
    ahp_hpb = _ahp_median(by, reps, "sefer_hpbmin1")
    c1 = (high_hs <= C1_UPPER_MAX
          and low_hr <= 1.0 <= high_hr
          and ahp_sefer == 0 and ahp_hpb > 0)
    c2 = (cold_census_median is not None
          and census_sefer < cold_census_median)
    c3 = inplace_zero_share >= C3_INPLACE_ZERO_SHARE and n_large_steps(scenario) >= 1
    c4 = (census_sefer > C4_CENSUS_MIN and low_sr > 1.0)
    # The coverage phrase is conditional (2026-12-19 run defect: the text used
    # to print "covers 1.0" unconditionally while the criterion LOGIC above
    # (`low_hr <= 1.0 <= high_hr`) always checked it correctly; print-only fix,
    # thresholds and verdicts untouched).
    covers_hr = low_hr <= 1.0 <= high_hr
    lines = [
        f"- C1 (H1, destination-span THP): hpbmin1/sefer point {point_hs:.4f} "
        f"upper {high_hs:.4f} <= {C1_UPPER_MAX}; hpbmin1/rmmin1 "
        f"[{low_hr:.4f}; {high_hr:.4f}] "
        + ("covers 1.0" if covers_hr else "does NOT cover 1.0")
        + f"; median AnonHugePages sefer {ahp_sefer} KiB, hpbmin1 {ahp_hpb} KiB -> "
        + ("FIRES" if c1 else "does not fire"),
        f"- C2 (H1b, cache-inherited policy): median warm sefer census "
        f"{census_sefer} vs cold census median "
        f"{cold_census_median if cold_census_median is not None else 'not provided'} -> "
        + ("FIRES (strictly secondary to C1)" if c2 else "does not fire"),
        f"- C3 (H2, missed in-place): share of sefer warm reps with "
        f"realloc_inplace == 0 is {inplace_zero_share:.3f} >= "
        f"{C3_INPLACE_ZERO_SHARE}, derived Large steps "
        f"{n_large_steps(scenario)} >= 1 -> " + ("FIRES" if c3 else "does not fire"),
        f"- C4 (H3, fresh-reservation cost): median sefer census "
        f"{census_sefer} > {C4_CENSUS_MIN}, sefer/rmmin1 lower CI "
        f"{low_sr:.4f} > 1.0 -> " + ("FIRES" if c4 else "does not fire"),
    ]
    fired = [name for name, hit in (("C1", c1), ("C2", c2), ("C3", c3), ("C4", c4)) if hit]
    if fired:
        lines.append(f"- PRIORITY: {fired[0]} fires first (order C1 > C2 > C3 > C4);"
                     + (f" also firing: {', '.join(fired[1:])}" if len(fired) > 1 else ""))
    else:
        lines.append(
            "- C5 residual: NO criterion fired -> the cause is NOT in the "
            "sefer-side mechanisms enumerated in the design; write the "
            "residual into OPEN_ITEMS with the per-rep counter table. NO "
            "default change is authorized by ANY outcome; both knobs stay "
            "opt-in."
        )
    return lines


def reduce_records(records, scenario: str, kind: str, reps: int,
                   cold_census_median=None) -> str:
    validate_records(records, scenario, kind, reps)
    by = {(r["rep"], r["arm"]): r for r in records}
    tcrit = tcrit_975(reps - 1)
    primary = scenario == PRIMARY_SCENARIO
    pairs = [
        ("sefer_hpbmin1", "sefer", "primary" if primary else "informational"),
        ("sefer_hpbmin1", "sefer_rmmin1", "primary" if primary else "informational"),
        ("sefer_rmmin1", "sefer", "context"),
        ("sefer", "mi", "context"),
        ("sefer_hpbmin1", "mi", "context"),
    ]
    lines = [
        f"# P609 job summary: scenario `{scenario}` "
        f"({reps} paired repetitions x 4 arms, one fresh process per arm/sample)",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc`. Metric: "
        "root `ns_per_op` = wall_ns / ops; paired per-rep log-ratio geometric "
        f"mean with Student-t 95% interval (df = {reps - 1}, tcrit = {tcrit:.6f}). "
        "Ratios within this one job only; never compared across jobs or hosts.",
        "",
        "| ratio | role | point [95% interval] |",
        "|---|---|---:|",
    ]
    for num, den, role in pairs:
        point, low, high = _ratio_ci(by, reps, num, den, tcrit)
        lines.append(
            f"| {num}/{den} | {role} | {point:.4f} [{low:.4f}; {high:.4f}] |"
        )

    def med(field, arm):
        return statistics.median(by[(rep, arm)][field] for rep in range(1, reps + 1))

    sefer_rss = med("peak_rss", "sefer")
    lines += [
        "",
        "| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) | "
        "dual-rule breach (> 1.10 AND > 64 MiB) |",
        "|---|---:|---:|---:|---|",
    ]
    for arm in ARMS:
        rss = med("peak_rss", arm)
        ratio = rss / sefer_rss
        delta_mib = (rss - sefer_rss) / MIB
        breach = "YES" if ratio > RSS_RATIO_RULE and delta_mib > RSS_DELTA_MIB else "no"
        lines.append(f"| {arm} | {rss / MIB:.1f} | {ratio:.4f} | {delta_mib:.1f} | {breach} |")

    lines += [
        "",
        "Post-timed-region THP coverage proxy (median `anon_huge_pages_kib`; "
        "explicitly NOT a fault count):",
        "",
        "| arm | median anon_huge_pages_kib |",
        "|---|---:|",
    ]
    for arm in ARMS:
        if arm == "mi":
            lines.append("| mi | n/a (frozen p454 record carries no field) |")
        else:
            lines.append(f"| {arm} | {_ahp_median(by, reps, arm)} |")

    lines += [
        "",
        "O3 path census (DERIVED: chain steps / Large steps with "
        f"SMALL_MAX={SMALL_MAX}) and ReallocMove fresh-advice census medians:",
        "",
        "| arm | realloc_calls median | inplace median | move_dest_large_realloc_move median | "
        "fresh-advice attempts median |",
        "|---|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        if arm == "mi":
            lines.append("| mi | n/a | n/a | n/a | null (no Sefer observer) |")
        else:
            c = [by[(rep, arm)]["realloc_counters"] for rep in range(1, reps + 1)]
            lines.append(
                f"| {arm} | {_median(x['realloc_calls'] for x in c)} | "
                f"{_median(x['realloc_inplace'] for x in c)} | "
                f"{_median(x['realloc_move_dest_large_realloc_move'] for x in c)} | "
                f"{_census_median(by, reps, arm)} |"
            )
    lines += [
        "",
        f"Derived O3 expectations for `{scenario}`: realloc_calls == "
        f"{n_steps(scenario)}; inplace + move_dest_large_realloc_move == "
        f"{n_large_steps(scenario)}.",
    ]
    lines += _decision_table(by, reps, tcrit, scenario, cold_census_median)
    lines += [
        "",
        "Numbers and flags only; the owner decides. No default change is "
        "authorized by ANY outcome (design C5).",
    ]
    return "\n".join(lines) + "\n"


def reduce_file(path: str, scenario: str, kind: str, reps: int,
                cold_census_median=None) -> str:
    return reduce_records(load_raw(path), scenario, kind, reps, cold_census_median)


# --- post-dispatch identity oracle (VOID) ------------------------------------


def identity(dir_path: str) -> None:
    """Fail-closed post-dispatch VOID oracle: verify the artifact directory
    carries the build string, source identity and all four binary hashes."""
    d = Path(dir_path)
    bin_sha = d / "bin.sha256"
    machine = d / "machine.txt"
    for path in (bin_sha, machine):
        if not path.is_file():
            fail(f"identity oracle: missing {path}")
    # bin.sha256 is `sha256sum` format: the second field may be a full path
    # (`target/p609-<scenario>/bin/<name>`, what the slot yml's sha256sum
    # writes) or a bare binary name; both are accepted, compared by BASENAME.
    # Everything else stays fail-closed: malformed lines, non-hex digests,
    # duplicate names, duplicate digests and any extra/missing binary.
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
    for token in (
        "features: production internals bench-internals",
        "git HEAD: ",
        "Cargo.lock SHA-256: ",
        "THP enabled: ",
        "THP defrag: ",
    ):
        if not any(line.startswith(token) for line in text.splitlines()):
            fail(f"identity oracle: machine.txt is missing a '{token}' line")
    print(f"p609 identity ok: {sorted(entries)}")


# --- synthetic fixtures -------------------------------------------------------

def _anon_for(arm: str) -> int:
    return {"sefer": 0, "sefer_rmmin1": 4096, "sefer_hpbmin1": 4096}[arm]


def _synthetic_records(scenario: str, reps: int, ratios=None, census=None,
                       inplace_zero=False):
    ratios = ratios or {}
    census = census or {}
    steps = n_steps(scenario)
    large = n_large_steps(scenario)
    sizes, _ = chain_steps(*SCENARIO_CHAIN[scenario])
    pid = 10_000
    records = []
    for rep in range(1, reps + 1):
        seed = rep * 7 + 3
        checksum = 900_000 + rep
        ops = SCENARIO_OPS[scenario]
        base_factor = {
            "sefer": ratios.get("sefer", 1.00),
            "sefer_rmmin1": ratios.get(
                "sefer_rmmin1", 0.55 if scenario in X2_SCENARIOS else 0.99),
            "sefer_hpbmin1": ratios.get(
                "sefer_hpbmin1", 0.52 if scenario in X2_SCENARIOS else 0.99),
            "mi": ratios.get("mi", 1.11 if scenario in X2_SCENARIOS else 1.02),
        }
        for arm in ARMS:
            pid += 1
            binary, allocator = ARM_META[arm]
            variation = 1.0 + 0.002 * ((rep % 7) - 3)
            ns_per_op = 1000.0 * base_factor[arm] * variation
            wall_ns = max(1, int(round(ns_per_op * ops)))
            ns_per_op = wall_ns / ops
            if arm == "mi":
                config = {key: None for key in sorted(p454.CONFIG_KEYS)}
                config["applicable"] = False
                path_oracle = {
                    "observer_name": None,
                    "observer_present": False,
                    "observer_count": None,
                    "advice_applicable": False,
                }
                counters = {key: None for key in COUNTER_KEYS}
                counters.update({"scope": SCOPE,
                                 "instrumentation": MI_INSTRUMENTATION})
                root_attempts = None
                root_applicable = False
                mi_record = _mk_record(rep, arm, binary, allocator, seed,
                                       ops, wall_ns, ns_per_op, checksum,
                                       pid, config, path_oracle, counters,
                                       root_attempts, root_applicable)
                mi_record["scenario"] = scenario
                records.append(mi_record)
                continue
            expected_tuple = _tuple_expected(*ARM_TUPLE[arm])
            config = {
                "applicable": True,
                "knob": ARM_KNOB[arm],
                "requested_realloc_min_bytes": ARM_TUPLE[arm][1],
                "requested_min_bytes": ARM_TUPLE[arm][0],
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
            attempts = census.get(arm, 1 if (arm == "sefer_rmmin1"
                                             and scenario in X2_SCENARIOS) else 0)
            applicable = arm == "sefer_rmmin1" and scenario in X2_SCENARIOS
            path_oracle = {
                "observer_name": OBSERVER_NAME,
                "observer_present": True,
                "observer_count": attempts,
                "advice_applicable": applicable,
            }
            root_attempts = attempts
            root_applicable = applicable
            if inplace_zero and arm == "sefer":
                inplace = 0
            else:
                inplace = large // 2
            dest_large_rm = large - inplace
            dest_small = steps - large
            counters = {
                "realloc_calls": steps,
                "realloc_inplace": inplace,
                "realloc_move_dest_small": dest_small,
                "realloc_move_dest_large_realloc_move": dest_large_rm,
                "realloc_move_dest_large_alloc": 0,
                "realloc_move_bytes": sum(sizes) + dest_small * 64,
                "realloc_move_origin_realloc_move": dest_large_rm + dest_small,
                "realloc_move_origin_alloc": 0,
                "scope": SCOPE,
                "instrumentation": SEFER_INSTRUMENTATION,
            }
            record = _mk_record(rep, arm, binary, allocator, seed, ops,
                                wall_ns, ns_per_op, checksum, pid, config,
                                path_oracle, counters, root_attempts,
                                root_applicable)
            record["scenario"] = scenario
            record["anon_huge_pages_kib"] = _anon_for(arm)
            records.append(record)
    return records


def _mk_record(rep, arm, binary, allocator, seed, ops, wall_ns, ns_per_op,
               checksum, pid, config, path_oracle, counters, root_attempts,
               root_applicable):
    peak = {"sefer": 5_000_000, "sefer_rmmin1": 7_000_000,
            "sefer_hpbmin1": 5_400_000, "mi": 20_000_000}[arm] + rep * 64
    return {
        "rep": rep,
        "schema": SCHEMA if arm != "mi" else SCHEMA_P454,
        "schema_version": SCHEMA_VERSION,
        "entrypoint": ENTRYPOINT,
        "scenario": "",
        "arm": arm,
        "binary": binary,
        "global_allocator": allocator,
        "seed": seed,
        "scale": 1,
        "ops": ops,
        "wall_ns": wall_ns,
        "ns_per_op": round(ns_per_op, 6),
        "peak_rss": peak,
        "end_rss": peak - 1024,
        "anon_huge_pages_kib": None if arm == "mi" else 0,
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
    }


def gen_fixtures(out_dir: str) -> None:
    """Write the synthetic fixtures. NEVER point at a real results dir."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pass_records = _synthetic_records(PRIMARY_SCENARIO, 80,
                                      ratios={"sefer_hpbmin1": 0.52})
    void_records = _synthetic_records(PRIMARY_SCENARIO, 80)
    for rec in void_records:
        if rec["arm"] == "sefer_rmmin1":
            rec["path_oracle"]["observer_count"] = 0
            rec["realloc_advice_attempts"] = 0
    for name, records in (("pass.jsonl", pass_records),
                          ("void.jsonl", void_records)):
        with open(out / name, "w", encoding="utf-8", newline="\n") as fh:
            for rec in records:
                fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
    print(f"p609 fixtures written: {out / 'pass.jsonl'}, {out / 'void.jsonl'}")


# --- slot yml contract check --------------------------------------------------

def check_slot_contract(slot_path=None) -> None:
    """Fail-closed textual contract with `p609_slot.yml`: scenario grid,
    4-arm build line, seed formula, rep count, frozen criteria constants."""
    if slot_path is None:
        slot_path = _HERE / "p609_slot.yml"
    text = Path(slot_path).read_text(encoding="utf-8")
    required = [
        "realloc_x2_warm",
        "realloc_x2_cold",
        "realloc_x1p25",
        "REPS: 80",
        "rep * 7 + 3",
        "p609_global_allocator_sefer ",
        "p609_global_allocator_sefer_rmmin1 ",
        "p609_global_allocator_sefer_hpbmin1 ",
        "p454_global_allocator_mimalloc ",
        "production internals bench-internals",
        "p609_slot_tools.py validate",
        "p609_slot_tools.py reduce",
        "anon_huge_pages_kib",
        "C1_UPPER_MAX = 0.60",
        "C3_INPLACE_ZERO_SHARE = 0.95",
        "C4_CENSUS_MIN = 1",
    ]
    for token in required:
        if token not in text:
            fail(f"slot contract: {Path(slot_path).name} is missing {token!r}")
    if "scenario: [phase]" in text or '"phase"' in text:
        fail("slot contract: the phase scenario must NOT be dispatched")


# --- selftest -----------------------------------------------------------------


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

    def expect_fail(name, records, scenario="realloc_x2_warm", reps=30):
        try:
            validate_records(records, scenario, "timing", reps)
        except Fail:
            return
        fail(f"{name}: validator accepted an invalid fixture")

    def positive(scenario):
        records = _synthetic_records(scenario, 30)
        validate_records(records, scenario, "timing", 30)
        text = reduce_records(records, scenario, "timing", 30)
        if "# P609 job summary" not in text or "sefer_hpbmin1/sefer" not in text:
            fail("reduced summary shape")

    def mutate(scenario, mutator, reps=30):
        records = _synthetic_records(scenario, reps)
        mutator(records)
        return records

    def neg_o1_conflict():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer":
                    rec["config"]["config_conflicts_delta"] = 1
                    return
        expect_fail("o1_conflict", mutate("realloc_x2_warm", m))

    def neg_o1_hpbmin1_min_bytes():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer_hpbmin1":
                    rec["config"]["resolved"]["min_bytes"] = DEFAULT_MIN_BYTES
                    return
        expect_fail("o1_hpbmin1_min_bytes", mutate("realloc_x2_warm", m))

    def neg_o2_missing_activation():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer_rmmin1":
                    rec["path_oracle"]["observer_count"] = 0
                    rec["realloc_advice_attempts"] = 0
                    return
        expect_fail("o2_missing_activation", mutate("realloc_x2_warm", m))

    def neg_o2_x1p25_nonzero():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer_rmmin1":
                    rec["path_oracle"]["observer_count"] = 1
                    rec["realloc_advice_attempts"] = 1
                    return
        expect_fail("o2_x1p25_nonzero", mutate("realloc_x1p25", m))

    def neg_o3_calls():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer":
                    rec["realloc_counters"]["realloc_calls"] += 1
                    return
        expect_fail("o3_calls_mismatch", mutate("realloc_x2_warm", m))

    def neg_o3_large():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer":
                    rec["realloc_counters"]["realloc_inplace"] += 1
                    return
        expect_fail("o3_large_mismatch", mutate("realloc_x2_warm", m))

    def neg_o3_move_identity():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer":
                    rec["realloc_counters"]["realloc_move_dest_small"] += 1
                    return
        expect_fail("o3_move_identity", mutate("realloc_x2_warm", m))

    def neg_anon_null_on_linux():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer":
                    rec["anon_huge_pages_kib"] = None
                    return
        expect_fail("anon_null_on_linux", mutate("realloc_x2_warm", m))

    def neg_anon_negative():
        def m(records):
            for rec in records:
                if rec["arm"] == "sefer_hpbmin1":
                    rec["anon_huge_pages_kib"] = -1
                    return
        expect_fail("anon_negative", mutate("realloc_x2_warm", m))

    def neg_anon_zero_on_non_linux():
        records = _synthetic_records("realloc_x2_warm", 30)
        for rec in records:
            if rec["arm"] == "sefer":
                rec["process"]["os"] = "windows"
        expect_fail("anon_zero_on_non_linux", records)

    def neg_schema_mix():
        records = _synthetic_records("realloc_x2_warm", 30)
        for rec in records:
            if rec["arm"] == "sefer":
                rec["schema"] = SCHEMA_P454
        expect_fail("sefer_record_with_p454_schema", records)

    def neg_mi_p609_schema():
        records = _synthetic_records("realloc_x2_warm", 30)
        for rec in records:
            if rec["arm"] == "mi":
                rec["schema"] = SCHEMA
        expect_fail("mi_record_with_p609_schema", records)

    def neg_permuted_arm():
        records = _synthetic_records("realloc_x2_warm", 30)
        sefer = next(r for r in records if r["arm"] == "sefer")
        mi = next(r for r in records if r["arm"] == "mi")
        sefer["arm"], mi["arm"] = mi["arm"], sefer["arm"]
        expect_fail("permuted_arm", records)

    def neg_truncated():
        records = _synthetic_records("realloc_x2_warm", 30)
        expect_fail("truncated_series", records[:-1], "realloc_x2_warm")

    def neg_seed_formula():
        records = _synthetic_records("realloc_x2_warm", 30)
        records[0]["seed"] = 999
        expect_fail("seed_not_rep7plus3", records)

    def neg_nonfinite_literal():
        try:
            strict_json_loads('{"ns_per_op":NaN}', "selftest")
        except Fail:
            return
        fail("strict_json_loads accepted NaN")

    def neg_nonfinite_field():
        records = _synthetic_records("realloc_x2_warm", 30)
        records[0]["ns_per_op"] = float("inf")
        expect_fail("ns_per_op_inf", records)

    def pos_criteria_c1():
        records = _synthetic_records(PRIMARY_SCENARIO, 30,
                                     ratios={"sefer_hpbmin1": 0.52,
                                             "sefer_rmmin1": 0.52})
        text = reduce_records(records, PRIMARY_SCENARIO, "timing", 30)
        if "- C1 (H1" not in text or "PRIORITY: C1" not in text:
            fail(f"C1 did not fire on its fixture:\n{text[-2000:]}")

    def pos_criteria_c2():
        records = _synthetic_records(PRIMARY_SCENARIO, 30,
                                     census={"sefer": 0, "sefer_rmmin1": 1})
        text = reduce_records(records, PRIMARY_SCENARIO, "timing", 30,
                              cold_census_median=2)
        if "PRIORITY: C2" not in text:
            fail("C2 did not fire on its fixture")

    def pos_criteria_c3():
        records = _synthetic_records(PRIMARY_SCENARIO, 30,
                                     inplace_zero=True,
                                     ratios={"sefer_hpbmin1": 0.95,
                                             "sefer_rmmin1": 0.95})
        text = reduce_records(records, PRIMARY_SCENARIO, "timing", 30)
        if "PRIORITY: C3" not in text:
            fail("C3 did not fire on its fixture")

    def pos_criteria_c4():
        records = _synthetic_records(PRIMARY_SCENARIO, 30,
                                     census={"sefer": 5, "sefer_rmmin1": 1},
                                     ratios={"sefer": 1.20,
                                             "sefer_rmmin1": 1.00,
                                             "sefer_hpbmin1": 1.20})
        text = reduce_records(records, PRIMARY_SCENARIO, "timing", 30)
        if "PRIORITY: C4" not in text:
            fail("C4 did not fire on its fixture")

    def pos_criteria_c5_residual():
        records = _synthetic_records(PRIMARY_SCENARIO, 30,
                                     census={"sefer": 1, "sefer_rmmin1": 1},
                                     ratios={"sefer_hpbmin1": 1.0,
                                             "sefer_rmmin1": 0.52})
        text = reduce_records(records, PRIMARY_SCENARIO, "timing", 30)
        if "C5 residual: NO criterion fired" not in text:
            fail("C5 residual not reported when C1-C4 all miss")

    def pos_cold_control_note():
        records = _synthetic_records("realloc_x2_cold", 30)
        text = reduce_records(records, "realloc_x2_cold", "timing", 30,
                              cold_census_median=None)
        if "control job" not in text:
            fail("cold control-job note missing")

    def pos_derived_counts():
        if n_steps("realloc_x2_cold") != 16 or n_steps("realloc_x2_warm") != 16:
            fail(f"x2 derived steps: {n_steps('realloc_x2_warm')}")
        if n_steps("realloc_x1p25") != 32:
            fail(f"x1p25 derived steps: {n_steps('realloc_x1p25')}")
        if n_large_steps("realloc_x1p25") != 0:
            fail(f"x1p25 must derive zero Large steps, got {n_large_steps('realloc_x1p25')}")
        if n_large_steps("realloc_x2_warm") < 1:
            fail("x2 must derive at least one Large step")

    def pos_committed_fixtures():
        fixtures = _HERE / "fixtures"
        pass_path = fixtures / "pass.jsonl"
        void_path = fixtures / "void.jsonl"
        if not pass_path.is_file() or not void_path.is_file():
            fail("committed fixtures missing (run gen-fixtures)")
        validate_records(load_raw(str(pass_path)), PRIMARY_SCENARIO, "timing", 80)
        try:
            validate_records(load_raw(str(void_path)), PRIMARY_SCENARIO, "timing", 80)
        except Fail:
            return
        fail("void.jsonl was accepted (O2 void oracle)")

    def _identity_dir(bin_sha_text):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="p609_identity_selftest_") as td:
            d = Path(td)
            (d / "bin.sha256").write_text(bin_sha_text, encoding="utf-8",
                                          newline="\n")
            (d / "machine.txt").write_text(
                "scenario: realloc_x2_warm\n"
                "features: production internals bench-internals\n"
                "git HEAD: " + "0" * 40 + "\n"
                "Cargo.lock SHA-256: " + "0" * 64 + "  Cargo.lock\n"
                "THP enabled: always [madvise] never\n"
                "THP defrag: always defer defer+madvise [madvise] never\n",
                encoding="utf-8", newline="\n")
            try:
                identity(str(d))
            except Fail:
                return False
            return True

    REAL_CI_LINE = (
        "%s  target/p609-realloc_x2_warm/bin/sefer\n"
        "%s  target/p609-realloc_x2_warm/bin/sefer_rmmin1\n"
        "%s  target/p609-realloc_x2_warm/bin/sefer_hpbmin1\n"
        "%s  target/p609-realloc_x2_warm/bin/mimalloc\n"
    ) % ("d" * 64, "a" * 64, "b" * 64, "c" * 64)

    def pos_identity_path_form():
        # the real CI bin.sha256 shape (full sha256sum paths) must be accepted
        if not _identity_dir(REAL_CI_LINE):
            fail("identity: real CI path-form bin.sha256 was rejected")

    def pos_identity_bare_names():
        bare = "".join("%s  %s\n" % (("d", "a", "b", "c")[i] * 64, name)
                       for i, name in enumerate(
                           ("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc")))
        if not _identity_dir(bare):
            fail("identity: bare-name bin.sha256 was rejected")

    def neg_identity_extra_name():
        bad = REAL_CI_LINE + ("e" * 64) + "  target/p609-realloc_x2_warm/bin/extra\n"
        if _identity_dir(bad):
            fail("identity: extra binary name was accepted")

    def neg_identity_missing_name():
        bad = "".join(line for line in REAL_CI_LINE.splitlines(True)
                      if "hpbmin1" not in line)
        if _identity_dir(bad):
            fail("identity: missing binary name was accepted")

    def neg_identity_duplicate_name():
        bad = REAL_CI_LINE + ("d" * 64) + "  target/p609-realloc_x2_warm/bin/sefer\n"
        if _identity_dir(bad):
            fail("identity: duplicate binary name was accepted")

    def neg_identity_non_hex():
        bad = REAL_CI_LINE.replace("d" * 64, "z" * 64, 1)
        if _identity_dir(bad):
            fail("identity: non-hex digest was accepted")

    def pos_slot_contract():
        check_slot_contract()

    check("positive derived O3 counts (16/16/32; x1p25 zero Large)", pos_derived_counts)
    check("positive warm x2 validate+reduce", lambda: positive("realloc_x2_warm"))
    check("positive cold x2 validate+reduce", lambda: positive("realloc_x2_cold"))
    check("positive x1p25 validate+reduce", lambda: positive("realloc_x1p25"))
    check("negative O1 config conflict", neg_o1_conflict)
    check("negative O1 hpbmin1 resolved min_bytes", neg_o1_hpbmin1_min_bytes)
    check("negative O2 missing activation", neg_o2_missing_activation)
    check("negative O2 x1p25 nonzero attempts", neg_o2_x1p25_nonzero)
    check("negative O3 realloc_calls census", neg_o3_calls)
    check("negative O3 Large-step census", neg_o3_large)
    check("negative O3 move-destination identity", neg_o3_move_identity)
    check("negative anon_huge_pages_kib null on linux", neg_anon_null_on_linux)
    check("negative anon_huge_pages_kib negative", neg_anon_negative)
    check("negative anon_huge_pages_kib value on non-linux", neg_anon_zero_on_non_linux)
    check("negative sefer record with p454 schema", neg_schema_mix)
    check("negative mi record with p609 schema", neg_mi_p609_schema)
    check("negative permuted arm", neg_permuted_arm)
    check("negative truncated series", neg_truncated)
    check("negative seed not rep*7+3", neg_seed_formula)
    check("negative JSON NaN literal", neg_nonfinite_literal)
    check("negative non-finite ns_per_op field", neg_nonfinite_field)
    check("positive C1 fires on its fixture", pos_criteria_c1)
    check("positive C2 fires on its fixture", pos_criteria_c2)
    check("positive C3 fires on its fixture", pos_criteria_c3)
    check("positive C4 fires on its fixture", pos_criteria_c4)
    check("positive C5 residual when nothing fires", pos_criteria_c5_residual)
    check("positive cold control-job note", pos_cold_control_note)
    check("positive committed fixtures (pass ok, void rejected)", pos_committed_fixtures)
    check("positive slot yml contract", pos_slot_contract)
    check("positive identity path-form bin.sha256 (real CI shape)", pos_identity_path_form)
    check("positive identity bare-name bin.sha256", pos_identity_bare_names)
    check("negative identity extra binary name", neg_identity_extra_name)
    check("negative identity missing binary name", neg_identity_missing_name)
    check("negative identity duplicate binary name", neg_identity_duplicate_name)
    check("negative identity non-hex digest", neg_identity_non_hex)

    if failures:
        for item in failures:
            print(f"FAIL: {item}")
        raise SystemExit(1)
    print(f"p609 selftest ok: {len(passed)} checks passed")
    for name in passed:
        print(f"  ok: {name}")


def _usage() -> None:
    print(
        "usage: p609_slot_tools.py --selftest | "
        "validate RAW.jsonl SCENARIO KIND REPS | "
        "reduce RAW.jsonl SCENARIO KIND REPS [COLD_CENSUS_MEDIAN] | "
        "census RAW.jsonl SCENARIO KIND REPS | "
        "identity DIR | gen-fixtures OUTDIR",
        file=sys.stderr,
    )
    raise SystemExit(2)


def main(argv) -> int:
    if not argv or argv[0] in ("--selftest", "selftest"):
        selftest()
        return 0
    cmd = argv[0]
    try:
        if cmd == "validate":
            if len(argv) != 5:
                _usage()
            raw, scenario, kind, reps_s = argv[1:]
            validate_file(raw, scenario, kind, int(reps_s))
            return 0
        if cmd == "reduce":
            if len(argv) not in (5, 6):
                _usage()
            raw, scenario, kind, reps_s = argv[1:5]
            cold = float(argv[5]) if len(argv) == 6 else None
            sys.stdout.write(reduce_file(raw, scenario, kind, int(reps_s), cold))
            return 0
        if cmd == "census":
            if len(argv) != 5:
                _usage()
            raw, scenario, kind, reps_s = argv[1:]
            records = load_raw(raw)
            validate_records(records, scenario, kind, int(reps_s))
            by = {(r["rep"], r["arm"]): r for r in records}
            print(_census_median(by, int(reps_s), "sefer"))
            return 0
        if cmd == "identity":
            if len(argv) != 2:
                _usage()
            identity(argv[1])
            return 0
        if cmd == "gen-fixtures":
            if len(argv) != 2:
                _usage()
            gen_fixtures(argv[1])
            return 0
    except Fail as exc:
        print(f"p609 {cmd}: {exc}", file=sys.stderr)
        return 1
    _usage()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
