#!/usr/bin/env python3
"""Build and verify the cargo-free P358 raw-data board (one slot, three runs).

P358: the G1 judge (one binary, so every Sefer arm runs the same code) measured
in a paired label rotation over five scenarios (large, large_dense, wild,
phase, vecgrow), 12 repetitions, six labels: b (sefer, the shipped default:
Always from 8 MiB), auto2 and auto4 (opt-in Auto mode at a 2 / 4 MiB minimum),
usable8 (Always from 8 MiB with the UsablePrefix extent), thp2 (Always from
2 MiB, fixed-minimum reference) and mi (mimalloc). Measurement only: this board
changes no runtime, default or feature.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import statistics
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT = BASE.parent / "P358_G1_AUTO_USABLE_PREFIX.md"
BOARD_BEGIN = "<!-- board:begin -->"
BOARD_END = "<!-- board:end -->"
SCENARIOS = ("large", "large_dense", "wild", "phase", "vecgrow")
MEDIAN_SCENARIOS = ("large", "large_dense", "wild")
LABELS = ("b", "auto2", "auto4", "usable8", "thp2", "mi")
ARMS = {"b": "sefer", "auto2": "sefer_auto2", "auto4": "sefer_auto4", "usable8": "sefer_usable8", "thp2": "sefer_thp2", "mi": "mi"}
TELEM_LABELS = ("auto2", "auto4")
CONFIG_LABELS = ("auto2", "auto4", "usable8", "thp2")
GRADIENT = "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, curve: Linear }"
HEX = re.compile(r"[0-9a-f]{64}")
FULL_CONFIG_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient", "extent", "origins")
LEGACY_CONFIG_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient")
CONFIG_CONFLICT_DELTA_KEYS = ("config_conflicts_delta", "tuple_conflicts_delta")
CONFIG_DELTA_KEYS = ("config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta")
RUN_NAMES = ("run1", "run2", "run3")
RUN_IDS = ("48194212772", "48194225369", "48194237523")
HOSTS = ("AMD EPYC 7763 64-Core Processor", "AMD EPYC 9V45 96-Core Processor", "INTEL(R) XEON(R) PLATINUM 8573C")
# The measured source HEAD comes from machine.txt of each run; machine.txt is
# the authority for the measured HEAD, never a presumption about the machines.
# It is a distinct identity from PR #453's arm-source branch head below (the
# slot ran on a slot commit on top of the arm branch before the merge, so the
# slot HEAD is NOT the pre-merge branch tip) and from the observed merge.
# Expected-head oracle: the machine.txt parsed value is the source of truth;
# this separately named constant exists only as a cross-check oracle and is
# never used as the returned/provenance/CSV/generated-identity HEAD value.
EXPECTED_HEAD = "4241a6f0adc8a4eb884ac0bccaa25a55e7cabad0"
# Arm-source branch head of PR #453, verified read-only in the observed origin
# history: it is the second parent of the merge commit below.
ARM_BRANCH_HEAD = "928bdc86f6aad25c10c8cb4d529da92131db3d24"
# Pull-request identity, verified in the observed origin/main history (read-only
# git): the Auto-arms PR is merged there; the measured slot HEAD above is a
# distinct source state on top of the arm branch head.
PR_NUMBER = "453"
PR_MERGE_HEAD = "02011d7c5e69e2699da2fa2919246350b5821b10"


def check_source_identities():
    # Three distinct source identities must all be well-formed and pairwise
    # distinct: arm-source branch head, measurement slot HEAD, observed merge.
    require(EXPECTED_HEAD != ARM_BRANCH_HEAD, "expected head must differ from the arm branch head")
    require(EXPECTED_HEAD != PR_MERGE_HEAD, "expected head must differ from the observed merge")
    require(ARM_BRANCH_HEAD != PR_MERGE_HEAD, "arm branch head must differ from the observed merge")
    for name, h in (("expected head", EXPECTED_HEAD), ("arm branch head", ARM_BRANCH_HEAD), ("merge", PR_MERGE_HEAD)):
        require(re.fullmatch(r"[0-9a-f]{40}", h) is not None, f"{name} must be a full 40-hex digest")
RUSTC_LINE = "rustc: rustc 1.100.1 (20ddd0171 2026-11-25)"
REPS = 12
# Matrix-derived totals, never hand-written literals: the design matrix fixes
# the per-run record count and the Auto telemetry record counts come from the
# loaded records themselves.
EXPECTED_RECORDS_PER_RUN = len(LABELS) * len(SCENARIOS) * REPS
TELEMETRY_RECORDS_PER_RUN_PER_LABEL = REPS * len(SCENARIOS)
MIB = 1024 * 1024
GUARD_RATIO = 1.10
GUARD_DELTA_BYTES = 64 * MIB
T = 2.201  # two-sided 95% Student-t, df = 11 (n = 12)
Q31 = 2147483648
CONTROL_FIELDS = ("selections", "premise_failures", "valid_observations", "invalidated_remote_reclaim", "invalidated_realloc", "errors", "resident_pages", "sampled_pages")
GROUP_RANGES = ("[0,1)", "[1,8)", "[8,32)", "[32,128)", "[128,512)", "[512,inf)")
# Pairs per run/scenario: arm versus the default (b) and versus mimalloc (mi).
PAIRS = (("auto2", "b"), ("auto4", "b"), ("usable8", "b"), ("thp2", "b"), ("b", "mi"), ("auto2", "mi"), ("auto4", "mi"), ("usable8", "mi"), ("thp2", "mi"))
TIME_PAIRS = PAIRS
RSS_PAIRS = PAIRS
# Guard outcome asserted on every run: cells (scenario, arm) whose median peak-RSS
# ratio AND median delta both exceed the owner thresholds (rule: ratio <= 1.10
# OR delta <= 64 MiB, evaluated per run x scenario x arm against b).
GUARD_FAIL_CELLS = {("large", "usable8"), ("large", "thp2"), ("wild", "thp2")}
# Guard denominator is always the default arm b; these are the numerator arms
# evaluated against it (3 runs x 5 scenarios x 4 arms = 60 guard cells).
GUARD_ARMS = ("auto2", "auto4", "usable8", "thp2")
# Config expectations per label (records decide presence; b and mi carry no
# thp_config in this slot: b is the shipped default measured without the
# internals config read-back and mi is mimalloc).
def expected_config(label):
    if label == "auto2":
        return {"mode": "Auto", "min_bytes": 2097152, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "Both"}, FULL_CONFIG_KEYS
    if label == "auto4":
        return {"mode": "Auto", "min_bytes": 4194304, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "Both"}, FULL_CONFIG_KEYS
    if label == "usable8":
        return {"mode": "Always", "min_bytes": 8388608, "budget_bytes": 0, "gradient": GRADIENT, "extent": "UsablePrefix", "origins": "Both"}, FULL_CONFIG_KEYS
    if label == "thp2":
        return {"mode": "Always", "min_bytes": 2097152, "budget_bytes": 0, "gradient": GRADIENT}, LEGACY_CONFIG_KEYS
    raise ValueError(f"no config for {label}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verdict(ok, message):
    # Verdict assertions are real assertions (documented performance verdicts),
    # separate from require(), which stays reserved for schema/data validation.
    assert ok, f"verdict: {message}"


def read_scalar(path):
    return path.read_text(encoding="ascii").strip()


def num(v):
    require(type(v) in (int, float) and not isinstance(v, bool) and math.isfinite(v), "value must be a finite int/float (bool rejected)")
    return v


def validate_record(r, where):
    required = ("rep", "label", "scenario", "arm", "seed", "scale", "checksum", "ns_per_op", "ns_per_op_raw", "peak_rss", "end_rss", "anon_huge_peak", "anon_huge_end", "faults", "kernel_ms", "user_ms", "config_conflicts", "smaps_errors")
    require(isinstance(r, dict), f"{where}: JSON record is not an object")
    require(all(k in r for k in required), f"{where}: missing required field")
    require(type(r["checksum"]) is int, f"{where}: checksum must be an exact int (bool/null rejected)")
    require(type(r["rep"]) is int and 1 <= r["rep"] <= REPS, f"{where}: invalid rep")
    require(r["label"] in LABELS and r["scenario"] in SCENARIOS, f"{where}: invalid label/scenario")
    require(r["arm"] == ARMS[r["label"]], f"{where}: label/arm mismatch")
    require(r["seed"] == 1 and r["scale"] == 1, f"{where}: seed/scale mismatch")
    require(num(r["ns_per_op"]) > 0 and num(r["peak_rss"]) > 0, f"{where}: nonpositive measurement")
    for k in ("ns_per_op_raw", "end_rss", "anon_huge_peak", "anon_huge_end", "faults", "kernel_ms", "user_ms", "smaps_errors"):
        require(num(r[k]) >= 0, f"{where}: invalid {k}")
    require(r["config_conflicts"] == 0, f"{where}: config conflicts nonzero")
    require(r["faults"] > 0 and r["kernel_ms"] >= 0, f"{where}: implausible faults/kernel_ms")
    if r["label"] in CONFIG_LABELS:
        require("thp_config" in r, f"{where}: config missing")
        cfg = r["thp_config"]
        require(isinstance(cfg, dict) and all(k in cfg for k in ("requested", "resolved", "process")), f"{where}: malformed thp_config")
        expected, keys = expected_config(r["label"])
        for level in ("requested", "resolved", "process"):
            v = cfg[level]
            require(isinstance(v, dict) and tuple(v.keys()) == keys, f"{where}: {level} config keys/order mismatch")
            require(type(v["min_bytes"]) is int and type(v["budget_bytes"]) is int, f"{where}: {level} min/budget must be ints")
            require(v == expected, f"{where}: {level} config mismatch (expected {r['label']} tuple)")
        require(cfg["requested"] == cfg["resolved"] == cfg["process"], f"{where}: requested/resolved/process not exact equal")
        for k in CONFIG_DELTA_KEYS:
            require(k in cfg and type(cfg[k]) is int, f"{where}: {k} missing/non-int")
        for k in CONFIG_CONFLICT_DELTA_KEYS:
            require(cfg[k] == 0, f"{where}: {k} nonzero")
        require(cfg["charged_bytes_delta"] == 0, f"{where}: charged_bytes_delta nonzero")
    else:
        require("thp_config" not in r, f"{where}: unexpected thp_config for {r['label']}")
    if r["label"] in TELEM_LABELS:
        require("auto_telemetry" in r, f"{where}: Auto telemetry missing")
        tele = r["auto_telemetry"]
        require(isinstance(tele, dict) and tuple(tele.keys()) == ("advice", "control_by_group", "learning_by_group"), f"{where}: auto_telemetry keys/order mismatch")
        advice = tele["advice"]
        require(isinstance(advice, dict) and tuple(advice.keys()) == ("alloc", "realloc_move"), f"{where}: advice keys/order mismatch")
        for key in ("alloc", "realloc_move"):
            v = advice[key]
            require(isinstance(v, dict) and tuple(v.keys()) == ("attempts", "submitted_bytes"), f"{where}: {key} keys/order mismatch")
            require(type(v["attempts"]) is int and type(v["submitted_bytes"]) is int and v["attempts"] >= 0 and v["submitted_bytes"] >= 0, f"{where}: invalid {key} telemetry")
        ctrl = tele["control_by_group"]
        require(isinstance(ctrl, list) and len(ctrl) == 6, f"{where}: control_by_group must have six group rows")
        for row in ctrl:
            require(isinstance(row, list) and len(row) == 8 and all(type(x) is int and x >= 0 for x in row), f"{where}: malformed control row")
        require(ctrl[4] == [0] * 8 and ctrl[5] == [0] * 8, f"{where}: groups 128-512/512-inf MiB must stay at zero in this harness")
        learn = tele["learning_by_group"]
        require(isinstance(learn, list) and len(learn) == 6, f"{where}: learning_by_group must have six group rows")
        for row in learn:
            require(isinstance(row, list) and len(row) == 5, f"{where}: malformed learning row shape")
            for pair in row[:3]:
                require(isinstance(pair, list) and len(pair) == 2 and all(type(x) is int and 0 <= x <= Q31 for x in pair), f"{where}: malformed learning state pair")
            require(all(type(x) is int and x >= 0 for x in row[3:]), f"{where}: applied/dropped deltas must be non-negative ints")
        for g in range(6):
            sel, pf, vo = ctrl[g][0], ctrl[g][1], ctrl[g][2]
            require(vo <= sel - pf, f"{where}: valid_observations exceed selections-minus-premise-failures in group {g}")
            e, m, share = learn[g][0], learn[g][1], learn[g][2]
            require(0 <= e[1] <= Q31 and 0 <= m[1] <= Q31, f"{where}: e/m estimator states out of range in group {g}")
            require(share[0] == Q31, f"{where}: share_before must be the 1.0 initial state in group {g}")
            require(share[1] <= Q31, f"{where}: share_after out of range in group {g}")
    else:
        require("auto_telemetry" not in r, f"{where}: unexpected Auto telemetry for {r['label']}")


def load_run(run, index):
    root = BASE / run
    machine_lines = (root / "machine.txt").read_text(encoding="utf-8").splitlines()
    head_lines = [line for line in machine_lines if line.startswith("git HEAD: ")]
    require(len(head_lines) == 1, f"{run}: machine.txt must contain exactly one 'git HEAD:' line")
    head = head_lines[0][len("git HEAD: "):].strip()
    require(re.fullmatch(r"[0-9a-f]{40}", head) is not None, f"{run}: machine.txt git HEAD must be a full 40-hex digest")
    require(head == EXPECTED_HEAD, f"{run}: parsed machine.txt HEAD does not match the expected-head oracle")
    require(f"cpu: {HOSTS[index]} (4 logical cores)" in machine_lines, f"{run}: host/core mismatch")
    require(RUSTC_LINE in machine_lines, f"{run}: rustc line mismatch")
    require("THP enabled: always [madvise] never" in machine_lines, f"{run}: THP enabled mismatch")
    require("THP defrag: always defer defer+madvise [madvise] never" in machine_lines, f"{run}: THP defrag mismatch")
    require(any(line.startswith("MemTotal: MemTotal:") for line in machine_lines), f"{run}: MemTotal line missing")
    binary_line = read_scalar(root / "bin.sha256").split()
    require(binary_line and HEX.fullmatch(binary_line[0]) is not None, f"{run}: malformed binary SHA-256")
    raw_path = root / "data/raw.jsonl.gz"
    require(raw_path.is_file(), f"{run}: missing raw gzip")
    with gzip.open(raw_path, "rb") as f:
        raw = f.read()
    rawsha = hashlib.sha256(raw).hexdigest()
    rawsha_expected = read_scalar(root / "raw.sha256")
    require(HEX.fullmatch(rawsha_expected) is not None, f"{run}: malformed raw SHA-256")
    rawbytes_text = read_scalar(root / "raw.bytes")
    require(re.fullmatch(r"[0-9]+", rawbytes_text) is not None, f"{run}: malformed raw byte count")
    require(rawsha == rawsha_expected, f"{run}: decompressed raw SHA-256 mismatch")
    require(len(raw) == int(rawbytes_text), f"{run}: decompressed raw byte count mismatch")
    records = []
    for n, line in enumerate(raw.splitlines(), 1):
        if line.startswith(b"{"):
            try:
                r = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                raise ValueError(f"{run}:{n}: invalid JSON") from e
            validate_record(r, f"{run}:{n}")
            records.append(r)
        else:
            # The slot inserts {"rep":..,"label":"..", after the opening brace via
            # sed; every other emitted line is a RESULT k=v diagnostic.
            require(re.fullmatch(rb"RESULT [A-Za-z0-9_]+=[^\r\n]+", line) is not None, f"{run}:{n}: invalid diagnostic line")
    require(len(records) == EXPECTED_RECORDS_PER_RUN, f"{run}: expected {EXPECTED_RECORDS_PER_RUN} JSON records")
    expected_matrix = {(rep, scenario, label) for rep in range(1, REPS + 1) for scenario in SCENARIOS for label in LABELS}
    seen = [(r["rep"], r["scenario"], r["label"]) for r in records]
    require(len(set(seen)) == EXPECTED_RECORDS_PER_RUN and set(seen) == expected_matrix, f"{run}: record matrix invalid/duplicate")
    by_group = {}
    for r in records:
        by_group.setdefault((r["rep"], r["scenario"]), []).append(r)
    for (rep, scenario), group in by_group.items():
        si = SCENARIOS.index(scenario)
        for k, r in enumerate(group):
            require(r["label"] == LABELS[(rep + si + k) % 6], f"{run}: positional rotation invalid at rep={rep}/{scenario}/k={k}")
        checks = {r["checksum"] for r in group}
        require(len(checks) == 1, f"{run}: checksum disagreement rep={rep}/{scenario}")
    tel_counts = {lab: sum(1 for r in records if r["label"] == lab and "auto_telemetry" in r) for lab in TELEM_LABELS}
    require(all(v == TELEMETRY_RECORDS_PER_RUN_PER_LABEL for v in tel_counts.values()), f"{run}: telemetry record counts {tel_counts} mismatch")
    return {"run": run, "id": RUN_IDS[index], "host": HOSTS[index], "head": head, "binary": binary_line[0], "rawsha": rawsha, "rawbytes": int(rawbytes_text), "rawgzbytes": raw_path.stat().st_size, "records": records}


def load():
    runs = [load_run(run, i) for i, run in enumerate(RUN_NAMES)]
    heads = {d["head"] for d in runs}
    require(len(heads) == 1, f"parsed machine.txt HEADs differ across runs: {sorted(heads)}")
    return runs


def paired(values):
    logs = [math.log(x) for x in values]
    mean = statistics.mean(logs)
    half = T * statistics.stdev(logs) / math.sqrt(len(logs))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def classify(ci):
    _, lo, hi = ci
    return "below" if hi < 1 else "above" if lo > 1 else "contains"


def median_text(value, measure):
    if measure in ("peak_rss", "anon_huge_peak", "end_rss", "anon_huge_end") and float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


def geo(ci):
    return ci[0]


def lookup_of(d):
    return {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}


def compute(runs):
    ratios = {}
    medians = {}
    rss_med = {}
    rss_delta = {}
    for d in runs:
        lk = lookup_of(d)
        for scenario in SCENARIOS:
            for num, den in TIME_PAIRS:
                ratios[(d["run"], scenario, num, den)] = paired([lk[(rep, scenario, num)]["ns_per_op"] / lk[(rep, scenario, den)]["ns_per_op"] for rep in range(1, REPS + 1)])
            for num, den in RSS_PAIRS:
                ratios[(d["run"], scenario, num, den, "rss")] = paired([lk[(rep, scenario, num)]["peak_rss"] / lk[(rep, scenario, den)]["peak_rss"] for rep in range(1, REPS + 1)])
                # Owner-guard quantity: ratio of per-cell medians (kept separate
                # from the paired per-repetition geometric mean above) and the
                # median delta in bytes.
                num_med = statistics.median(lk[(rep, scenario, num)]["peak_rss"] for rep in range(1, REPS + 1))
                den_med = statistics.median(lk[(rep, scenario, den)]["peak_rss"] for rep in range(1, REPS + 1))
                rss_med[(d["run"], scenario, num, den)] = num_med / den_med
                rss_delta[(d["run"], scenario, num, den)] = num_med - den_med
        for scenario in MEDIAN_SCENARIOS:
            for label in LABELS:
                medians[(d["run"], scenario, label)] = {m: statistics.median(lk[(rep, scenario, label)][m] for rep in range(1, REPS + 1)) for m in ("ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms")}
    return {"ratios": ratios, "medians": medians, "rss_med": rss_med, "rss_delta": rss_delta}


def activation(runs):
    rows = []
    for label in TELEM_LABELS:
        recs = [r for d in runs for r in d["records"] if r["label"] == label]
        at = [r["auto_telemetry"] for r in recs]
        alloc_active = [r for r in recs if r["auto_telemetry"]["advice"]["alloc"]["attempts"] > 0]
        rm_active = [r for r in recs if r["auto_telemetry"]["advice"]["realloc_move"]["attempts"] > 0]
        rows.append({
            "label": label,
            "records": len(recs),
            "alloc_attempts": sum(r["auto_telemetry"]["advice"]["alloc"]["attempts"] for r in recs),
            "alloc_bytes": sum(r["auto_telemetry"]["advice"]["alloc"]["submitted_bytes"] for r in recs),
            "rm_attempts": sum(r["auto_telemetry"]["advice"]["realloc_move"]["attempts"] for r in recs),
            "rm_bytes": sum(r["auto_telemetry"]["advice"]["realloc_move"]["submitted_bytes"] for r in recs),
            "alloc_active": len(alloc_active),
            "alloc_scenarios": "/".join(sorted({r["scenario"] for r in alloc_active}, key=SCENARIOS.index)),
            "alloc_med_attempts": statistics.median(r["auto_telemetry"]["advice"]["alloc"]["attempts"] for r in recs),
            "alloc_med_attempts_active": statistics.median(r["auto_telemetry"]["advice"]["alloc"]["attempts"] for r in alloc_active) if alloc_active else 0,
            "alloc_med_bytes": statistics.median(r["auto_telemetry"]["advice"]["alloc"]["submitted_bytes"] for r in recs),
            "alloc_med_bytes_active": statistics.median(r["auto_telemetry"]["advice"]["alloc"]["submitted_bytes"] for r in alloc_active) if alloc_active else 0,
            "rm_active": len(rm_active),
            "rm_scenarios": "/".join(sorted({r["scenario"] for r in rm_active}, key=SCENARIOS.index)) or "none",
            "rm_med_attempts": statistics.median(r["auto_telemetry"]["advice"]["realloc_move"]["attempts"] for r in rm_active) if rm_active else 0,
            "rm_med_attempts_all": statistics.median(r["auto_telemetry"]["advice"]["realloc_move"]["attempts"] for r in recs),
            "rm_med_bytes_all": statistics.median(r["auto_telemetry"]["advice"]["realloc_move"]["submitted_bytes"] for r in recs),
            "rm_med_bytes": statistics.median(r["auto_telemetry"]["advice"]["realloc_move"]["submitted_bytes"] for r in rm_active) if rm_active else 0,
            "advised_bytes": sum(r["thp_config"]["advised_bytes_delta"] for r in recs),
            "charged_bytes": sum(r["thp_config"]["charged_bytes_delta"] for r in recs),
            "advised_med_bytes": statistics.median(r["thp_config"]["advised_bytes_delta"] for r in recs),
        })
    return rows


def scenario_learning(runs, scenario):
    rows = []
    for label in TELEM_LABELS:
        recs = [r for d in runs for r in d["records"] if r["label"] == label and r["scenario"] == scenario]
        for g in range(6):
            learn = [r["auto_telemetry"]["learning_by_group"][g] for r in recs]
            finals = [l[2][1] for l in learn]
            if not any(v != Q31 for v in finals) and not any(l[3] > 0 for l in learn):
                continue
            rows.append({
                "label": label,
                "scenario": scenario,
                "group": g,
                "range": GROUP_RANGES[g],
                "records": len(recs),
                "full_records": sum(1 for v in finals if v == Q31),
                "reduced_records": sum(1 for v in finals if v < Q31),
                "zero_records": sum(1 for v in finals if v == 0),
                "final_min": min(finals) / Q31,
                "final_max": max(finals) / Q31,
            })
    return rows


def learning_table(runs):
    rows = []
    for label in TELEM_LABELS:
        recs = [r for d in runs for r in d["records"] if r["label"] == label]
        for g in range(6):
            ctrl = [r["auto_telemetry"]["control_by_group"][g] for r in recs]
            learn = [r["auto_telemetry"]["learning_by_group"][g] for r in recs]
            sel = sum(c[0] for c in ctrl)
            if sel == 0:
                continue
            rows.append({
                "label": label,
                "group": g,
                "range": GROUP_RANGES[g],
                "selections": sel,
                "premise_failures": sum(c[1] for c in ctrl),
                "valid_observations": sum(c[2] for c in ctrl),
                "invalidated_remote_reclaim": sum(c[3] for c in ctrl),
                "invalidated_realloc": sum(c[4] for c in ctrl),
                "errors": sum(c[5] for c in ctrl),
                "resident_pages": sum(c[6] for c in ctrl),
                "sampled_pages": sum(c[7] for c in ctrl),
                "applied_records": sum(1 for l in learn if l[3] > 0),
                "records": len(recs),
                "share_before": statistics.median(l[2][0] for l in learn) / Q31,
                "share_after_min": min(l[2][1] for l in learn) / Q31,
                "share_after_max": max(l[2][1] for l in learn) / Q31,
                "reduced_records": sum(1 for l in learn if l[2][1] < Q31),
                "zero_share_records": sum(1 for l in learn if l[2][1] == 0),
            })
    return rows


def telemetry_matrix(runs):
    # Per run x scenario x arm (auto2/auto4) telemetry cell: records carrying
    # auto_telemetry out of the loaded matrix cell size (N of M), advice
    # attempts/bytes per origin, control columns summed over all six groups,
    # and the share_after range across all six groups on the Q31 scale.
    cells = []
    for d in runs:
        lk = lookup_of(d)
        for scenario in SCENARIOS:
            for label in TELEM_LABELS:
                recs = [lk[(rep, scenario, label)] for rep in range(1, REPS + 1)]
                tel = [r["auto_telemetry"] for r in recs]
                ctrl = [t["control_by_group"] for t in tel]
                col = lambda i: sum(row[i] for cr in ctrl for row in cr)
                shares = [l[2][1] for t in tel for l in t["learning_by_group"]]
                cells.append({
                    "run": d["run"],
                    "scenario": scenario,
                    "label": label,
                    "records": len(recs),
                    "telemetry_records": sum(1 for r in recs if "auto_telemetry" in r),
                    "alloc_attempts": sum(t["advice"]["alloc"]["attempts"] for t in tel),
                    "alloc_bytes": sum(t["advice"]["alloc"]["submitted_bytes"] for t in tel),
                    "rm_attempts": sum(t["advice"]["realloc_move"]["attempts"] for t in tel),
                    "rm_bytes": sum(t["advice"]["realloc_move"]["submitted_bytes"] for t in tel),
                    "selections": col(0),
                    "premise_failures": col(1),
                    "valid_observations": col(2),
                    "invalidated_remote_reclaim": col(3),
                    "invalidated_realloc": col(4),
                    "errors": col(5),
                    "resident_pages": col(6),
                    "sampled_pages": col(7),
                    "share_after_min": min(shares),
                    "share_after_max": max(shares),
                })
    return cells


def check_verdicts(runs, computed, act, learning, cells):
    ratios = computed["ratios"]
    rss_med = computed["rss_med"]
    rss_delta = computed["rss_delta"]

    def geos(pair, scenario):
        return [geo(ratios[(d["run"], scenario, *pair)]) for d in runs]

    # Per-cell RSS owner guard relative to b: pass iff median ratio <= 1.10 OR
    # median delta <= 64 MiB; assert the full observed fail set on every run and
    # record the exact threshold-boundary delta values encountered.
    observed_fail = set()
    for d in runs:
        for scenario in SCENARIOS:
            for num, den in ((a, "b") for a in GUARD_ARMS):
                rm_ = rss_med[(d["run"], scenario, num, den)]
                dl_ = rss_delta[(d["run"], scenario, num, den)]
                both_exceeded = rm_ > GUARD_RATIO and dl_ > GUARD_DELTA_BYTES
                if both_exceeded:
                    observed_fail.add((scenario, num))
                verdict(both_exceeded == ((scenario, num) in GUARD_FAIL_CELLS), f"guard outcome for {num}/{scenario} in {d['run']} (median ratio {rm_:.4f}, median delta {dl_ / MIB:.2f} MiB)")
    verdict(observed_fail == GUARD_FAIL_CELLS, f"guard fail set {sorted(observed_fail)} differs from expected {sorted(GUARD_FAIL_CELLS)}")
    # Arithmetic violation count over EVERY guard cell (run x scenario x arm
    # versus b), derived from the data, never hard-coded: the per-cell identity
    # set must be exactly GUARD_FAIL_CELLS replicated over the runs.
    guard_fail_cells = {(d["run"], s, a) for d in runs for s in SCENARIOS for a in GUARD_ARMS
                        if rss_med[(d["run"], s, a, "b")] > GUARD_RATIO and rss_delta[(d["run"], s, a, "b")] > GUARD_DELTA_BYTES}
    guard_violations = sum(1 for d in runs for s in SCENARIOS for a in GUARD_ARMS
                           if rss_med[(d["run"], s, a, "b")] > GUARD_RATIO and rss_delta[(d["run"], s, a, "b")] > GUARD_DELTA_BYTES)
    verdict(guard_fail_cells == {(d["run"], s, a) for d in runs for (s, a) in GUARD_FAIL_CELLS}, f"guard violating cell identities {sorted(guard_fail_cells)} differ from the expected set")
    verdict(guard_violations == len(GUARD_FAIL_CELLS) * len(RUN_NAMES), f"derived guard violation count {guard_violations} is not every failing (scenario, arm) pair in every run")
    verdict(guard_violations == len(guard_fail_cells), "derived guard violation count disagrees with the derived identity set")
    # Auto downsizing on sparse large vs RSS-neutral on dense large_dense.
    for d in runs:
        for arm in ("auto2", "auto4"):
            lt = classify(ratios[(d["run"], "large", arm, "b")])
            verdict(lt == "below", f"large {arm}/b time not wholly below 1 in {d['run']}")
            lr = rss_med[(d["run"], "large", arm, "b")]
            ldl = rss_delta[(d["run"], "large", arm, "b")]
            verdict(lr < 1.0 and ldl < 0, f"large {arm}/b peak RSS not below b in {d['run']} (ratio {lr:.4f})")
            dr = rss_med[(d["run"], "large_dense", arm, "b")]
            verdict(0.999 <= dr <= 1.001, f"large_dense {arm}/b peak RSS not neutral in {d['run']} (ratio {dr:.4f})")
            # Auto is close to b on large_dense: never a large gain, never a
            # large loss; every run's interval stays within a small band of 1
            # and the interval of the slowest host run still contains 1.
            # Per-run dense direction, derived from the numeric interval: both
            # Auto arms are wholly above 1 on run1 and run2 (AMD hosts) and
            # their intervals contain 1 only on run3 (the Intel host).
            g, lo, hi = ratios[(d["run"], "large_dense", arm, "b")]
            verdict(0.98 <= g <= 1.06, f"large_dense {arm}/b geometric mean outside the observed band in {d['run']}: {g:.4f}")
            cls = classify((g, lo, hi))
            expected_cls = "contains" if d["run"] == "run3" else "above"
            verdict(cls == expected_cls, f"large_dense {arm}/b interval classification {cls} in {d['run']} (expected {expected_cls})")
        # usable8/thp2: dense gain wholly below 1 on every run.
        for arm in ("usable8", "thp2"):
            verdict(classify(ratios[(d["run"], "large_dense", arm, "b")]) == "below", f"large_dense {arm}/b not wholly below 1 in {d['run']}")
            verdict(classify(ratios[(d["run"], "large", arm, "b")]) == "above", f"large {arm}/b not wholly above 1 in {d['run']}")
    verdict(all(classify(ratios[("run3", "large_dense", arm, "b")]) == "contains" for arm in ("auto2", "auto4")), "large_dense auto/b must contain 1 on the slowest-host run")
    # No tested Sefer arm reaches the dense throughput of mimalloc; every
    # arm's dense sefer/mi interval is wholly above 1 and its geometric mean
    # stays above the owner's 1.10 threshold (P353 context).
    for d in runs:
        for arm in ("b", "auto2", "auto4", "usable8", "thp2"):
            ci = ratios[(d["run"], "large_dense", arm, "mi")]
            verdict(classify(ci) == "above" and geo(ci) > GUARD_RATIO, f"large_dense {arm}/mi not wholly above the owner threshold in {d['run']}")
    # wild: Auto2 keeps b's time on run1 (AMD EPYC 7763, interval contains 1)
    # while run2 (AMD EPYC 9V45) and the Intel run3 both have intervals wholly
    # above 1; its peak RSS ratio exceeds the ratio guard
    # while the delta stays inside the 64 MiB arm.
    verdict(classify(ratios[("run1", "wild", "auto2", "b")]) == "contains", "wild auto2/b run1 classification mismatch")
    verdict(classify(ratios[("run2", "wild", "auto2", "b")]) == "above", "wild auto2/b run2 classification mismatch")
    verdict(classify(ratios[("run3", "wild", "auto2", "b")]) == "above", "wild auto2/b Intel-run classification mismatch")
    # Dense fault-median direction support, per run: auto2 must carry the
    # highest fault median among the Sefer arms in every run (association
    # observed on medians, not causation).
    for d in runs:
        faults = {a: computed["medians"][(d["run"], "large_dense", a)]["faults"] for a in LABELS if a != "mi"}
        for other in ("b", "auto4", "usable8", "thp2"):
            verdict(faults["auto2"] > faults[other], f"large_dense auto2 fault median not above {other} in {d['run']}")
    for d in runs:
        rm_ = rss_med[(d["run"], "wild", "auto2", "b")]
        dl_ = rss_delta[(d["run"], "wild", "auto2", "b")]
        verdict(rm_ > GUARD_RATIO and 0 < dl_ <= GUARD_DELTA_BYTES, f"wild auto2/b must pass the guard via the delta arm only in {d['run']} (ratio {rm_:.4f}, delta {dl_ / MIB:.2f} MiB)")
    # thp2 on wild breaches on the boundary: the median delta sits just above
    # the 64 MiB threshold arm; record the exact value for the report.
    for d in runs:
        dl_ = rss_delta[(d["run"], "wild", "thp2", "b")]
        verdict(GUARD_DELTA_BYTES < dl_ <= GUARD_DELTA_BYTES + 4 * MIB, f"wild thp2/b delta not near the 64 MiB boundary in {d['run']}: {dl_ / MIB:.2f} MiB")
    # Activation: alloc-origin advice appears only on the wave scenarios;
    # realloc-move advice appears only on vecgrow (this slot's Auto arms use
    # origins Both, so both origins are legal, and the data shows where each
    # actually fires).
    for row in act:
        verdict(row["records"] == len(RUN_NAMES) * TELEMETRY_RECORDS_PER_RUN_PER_LABEL, f"{row['label']} telemetry record count mismatch")
        if row["label"] == "auto2":
            verdict(row["alloc_scenarios"] == "large/large_dense/wild", f"auto2 alloc activation scenarios {row['alloc_scenarios']}")
            verdict(row["alloc_active"] == 36 * len(RUN_NAMES), f"auto2 alloc active records {row['alloc_active']}")
        else:
            verdict(row["alloc_scenarios"] == "large/large_dense", f"auto4 alloc activation scenarios {row['alloc_scenarios']}")
            verdict(row["alloc_active"] == 24 * len(RUN_NAMES), f"auto4 alloc active records {row['alloc_active']}")
        verdict(row["alloc_active"] < row["records"], f"{row['label']} alloc active records must be a strict subset (median over all records is zero)")
        if row["label"] == "auto2":
            verdict(row["alloc_med_bytes"] > 0 and row["alloc_med_bytes_active"] > 0, "auto2 alloc medians must be positive (36 of 60 records activate per run)")
        else:
            verdict(row["alloc_med_bytes"] == 0 and row["alloc_med_bytes_active"] > 0, "auto4 alloc median over all records must be zero (24 of 60 activate)")
        verdict(row["rm_scenarios"] == "vecgrow" and row["rm_active"] == 12 * len(RUN_NAMES), f"{row['label']} realloc_move activation {row['rm_scenarios']}/{row['rm_active']}")
        verdict(row["charged_bytes"] == 0, f"{row['label']} charged bytes must stay zero")
    # Learning: selections only in groups 1-3 in this harness; every valid
    # observation is applied at most once and applied-delta records are a
    # subset; the group-2 share can fall all the way to zero.
    for row in learning:
        verdict(row["group"] in (1, 2, 3), f"unexpected learning group {row['group']}")
        verdict(row["valid_observations"] <= row["selections"] - row["premise_failures"], f"group {row['group']} {row['label']} observation count inconsistent")
        verdict(row["errors"] == 0 and row["invalidated_remote_reclaim"] == 0 and row["invalidated_realloc"] == 0 and row["premise_failures"] == 0, f"group {row['group']} {row['label']} unexpected nonzero failure/invalidation counters")
        verdict(row["applied_records"] <= row["records"], f"group {row['group']} {row['label']} applied-record count exceeds records")
        verdict(0.0 <= row["share_after_min"] <= row["share_after_max"] <= 1.0, f"group {row['group']} {row['label']} share range invalid")
        verdict(row["reduced_records"] <= row["records"] and row["zero_share_records"] <= row["reduced_records"], f"group {row['group']} {row['label']} reduced/zero share record counts inconsistent")
    verdict({(r["label"], r["group"]) for r in learning} == {("auto2", 1), ("auto2", 2), ("auto2", 3), ("auto4", 1), ("auto4", 2), ("auto4", 3)}, "learning groups mismatch")
    # Run x scenario x arm telemetry cells: the telemetry record count must
    # match the loaded matrix (12 of 12 per cell), sum to 120 Auto telemetry
    # records per run and 360 overall; the control columns must reconcile with
    # the slot-wide learning table sums.
    for c in cells:
        verdict(c["telemetry_records"] == REPS, f"telemetry cell {c['run']}/{c['scenario']}/{c['label']} does not cover the whole matrix cell")
        verdict(0 <= c["share_after_min"] <= c["share_after_max"] <= Q31, f"telemetry cell {c['run']}/{c['scenario']}/{c['label']} share range invalid")
    for d in runs:
        # Expected per-run Auto telemetry records are derived from the actual
        # loaded matrix (every auto2/auto4 record of this run), not from a
        # hand-written total.
        matrix_per_run = sum(1 for r in d["records"] if r["label"] in TELEM_LABELS and "auto_telemetry" in r)
        per_run = sum(c["telemetry_records"] for c in cells if c["run"] == d["run"])
        verdict(per_run == matrix_per_run, f"{d['run']} Auto telemetry record total {per_run} mismatch against the loaded matrix ({matrix_per_run})")
    matrix_total = sum(1 for d in runs for r in d["records"] if "auto_telemetry" in r)
    verdict(sum(c["telemetry_records"] for c in cells) == matrix_total, f"overall Auto telemetry record total mismatch against the loaded matrix ({matrix_total})")
    for label in TELEM_LABELS:
        for field in ("selections", "premise_failures", "valid_observations", "invalidated_remote_reclaim", "invalidated_realloc", "errors", "resident_pages", "sampled_pages"):
            cell_total = sum(c[field] for c in cells if c["label"] == label)
            table_total = sum(r[field] for r in learning if r["label"] == label)
            verdict(cell_total == table_total, f"{label} {field}: telemetry cell sum {cell_total} disagrees with learning table {table_total}")
    g2 = [r for r in learning if r["group"] == 2]
    verdict(all(r["share_after_min"] == 0.0 for r in g2), "group 2 share must reach zero after learning")
    # Scenario-split learning facts (computed per scenario, not from slot-wide
    # min/max): on large_dense every Auto telemetry record's final share stays
    # at the initial 1.0 state for every group with selections; on large the
    # final share is reduced for every record in groups 1-2 (and constant), and
    # untouched in group 3.
    dense_learn = scenario_learning(runs, "large_dense")
    large_learn = scenario_learning(runs, "large")
    for row in dense_learn:
        verdict(row["full_records"] == row["records"], f"dense learning share not full for {row['label']} g{row['group']} ({row['full_records']} of {row['records']} full)")
    verdict({(r["label"], r["group"]) for r in dense_learn} == {("auto2", 1), ("auto2", 2), ("auto4", 1), ("auto4", 2)}, "dense learning group set mismatch")
    for row in large_learn:
        if row["group"] in (1, 2):
            verdict(row["reduced_records"] == row["records"], f"large learning share not reduced for {row['label']} g{row['group']} ({row['reduced_records']} of {row['records']})")
            verdict(row["final_min"] == row["final_max"], f"large final share not constant for {row['label']} g{row['group']}")
        else:
            verdict(row["reduced_records"] == 0, f"unexpected large reduction in g{row['group']} for {row['label']}")
    verdict({(r["label"], r["group"]) for r in large_learn if r["group"] in (1, 2)} == {("auto2", 1), ("auto2", 2), ("auto4", 1), ("auto4", 2)}, "large learning reduced-group set mismatch")


def fmt_ci(ci):
    return f"{geo(ci):.4f} [{ci[1]:.4f}; {ci[2]:.4f}]"


def render():
    check_source_identities()
    runs = load()
    computed = compute(runs)
    act = activation(runs)
    learning = learning_table(runs)
    cells = telemetry_matrix(runs)
    check_verdicts(runs, computed, act, learning, cells)
    dense_learn = scenario_learning(runs, "large_dense")
    large_learn = scenario_learning(runs, "large")
    ratios, medians = computed["ratios"], computed["medians"]
    total_records = sum(len(d["records"]) for d in runs)
    md = ["# P358 Auto / UsablePrefix board", "", f"All ratios name numerator / denominator. Time ratios are paired geometric means and two-sided 95% Student-t confidence intervals from {REPS} paired repetition log ratios (t={T}, df={REPS - 1}); `<1` means the numerator is faster/smaller. RSS tables give BOTH the paired per-repetition geometric mean and the owner-guard ratio of medians. `ns_per_op` is ns/op; `peak_rss` and `anon_huge_peak` are bytes; `faults` are counts; `kernel_ms` is milliseconds. No across-host pooled estimate is made: every row belongs to one run on one host.", "", f"The positional label rotation is `labels[(rep + scenario_index + k) % {len(LABELS)}]`, rep=1..{REPS} and scenario_index=0..{len(SCENARIOS) - 1}; {REPS} is two full cycles of {len(LABELS)} labels, so every label takes every position exactly twice per scenario (verified against the records). The slot inserts `rep`/`label` into each JSON line with `sed`; every non-JSON line validates as `RESULT k=v`.", ""]
    md += ["## Run provenance", "", "| Run | Run ID | Host | Measured HEAD (machine.txt) | rustc | Binary SHA-256 | Decompressed raw SHA-256 | Decompressed raw bytes | Compressed gzip bytes |", "|---|---|---|---|---|---|---|---:|---:|"]
    for d in runs:
        md.append(f"| {d['run']} | {d['id']} | {d['host']} (4 logical cores; Linux THP `always [madvise] never`, defrag `madvise`) | `{d['head']}` | `{RUSTC_LINE.split(': ', 1)[1]}` | `{d['binary']}` | `{d['rawsha']}` | {d['rawbytes']} | {d['rawgzbytes']} |")
    md += ["", "All three runs decompress to exactly the committed `raw.sha256` digest and `raw.bytes` count; the binary is hashed (`bin.sha256`), not uploaded, by the slot workflow. The slot was built once and the single binary was copied to `OUT/bin/vj`, so every Sefer arm ran the same code.", ""]
    md += ["## Paired timing ratios (ns_per_op)", "", "Each entry: geometric mean [95% CI] over the 12 paired repetitions of one run.", ""]
    for s in SCENARIOS:
        head = " | ".join("/".join(p) for p in TIME_PAIRS)
        md += [f"### {s}", "", f"| Run | {head} |", "|---|" + "---:|" * len(TIME_PAIRS)]
        for d in runs:
            md.append("| " + d["run"] + " | " + " | ".join(fmt_ci(ratios[(d["run"], s, *p)]) for p in TIME_PAIRS) + " |")
        md.append("")
    md += ["## Peak-RSS ratios", "", "Each entry: paired per-repetition geometric mean [95% CI] of peak_rss ratios.", ""]
    for s in SCENARIOS:
        head = " | ".join("/".join(p) for p in RSS_PAIRS)
        md += [f"### {s}", "", f"| Run | {head} |", "|---|" + "---:|" * len(RSS_PAIRS)]
        for d in runs:
            md.append("| " + d["run"] + " | " + " | ".join(fmt_ci(ratios[(d["run"], s, *p, "rss")]) for p in RSS_PAIRS) + " |")
        md.append("")
    md += [f"## Per-cell RSS owner guard relative to `b`", "", f"Rule per run×scenario×arm, evaluated only for the {len(GUARD_ARMS)} numerator arms against the default denominator `b` (the guard is not defined against `mi`): `ratio of median peak_rss <= 1.10 OR median delta <= 64 MiB` (both computed on the 12-repetition median peak RSS of the cell; negative deltas satisfy the delta arm). Status `violates` means both conditions are exceeded. This table covers all {len(RUN_NAMES) * len(SCENARIOS) * len(GUARD_ARMS)} guard cells.", "", "| Run | Scenario | Arm/b | median ratio | median delta (MiB) | Status |", "|---|---|---|---:|---:|---|"]
    boundary_lines = []
    for d in runs:
        for s in SCENARIOS:
            for num in GUARD_ARMS:
                rm_ = computed["rss_med"][(d["run"], s, num, "b")]
                dl_ = computed["rss_delta"][(d["run"], s, num, "b")]
                status = "violates" if rm_ > GUARD_RATIO and dl_ > GUARD_DELTA_BYTES else "within"
                md.append(f"| {d['run']} | {s} | {num} | {rm_:.4f} | {dl_ / MIB:+.2f} | {status} |")
                if status == "violates" and GUARD_DELTA_BYTES < dl_ <= GUARD_DELTA_BYTES + 4 * MIB:
                    boundary_lines.append(f"{d['run']} {s} {num} median delta {dl_} bytes ({dl_ / MIB:.2f} MiB, ratio of median peak_rss {rm_:.4f})")
    md += ["", "Threshold-boundary cells (median delta within a small margin above the 64 MiB arm, still exceeding it): " + ("; ".join(boundary_lines) if boundary_lines else "none") + ".", ""]
    md += [f"## Per-label medians for `large`, `large_dense`, `wild`", "", f"Median over {REPS} repetitions per run and label; RSS and anon-huge are bytes; the anon-huge share is median(anon_huge_peak) / median(peak_rss).", "", "| Run | Scenario | Label | ns_per_op (ns/op) | peak_rss (bytes) | anon_huge_peak (bytes) | anon-huge share of peak_rss | faults (count) | kernel_ms (ms) |", "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for s in MEDIAN_SCENARIOS:
        for d in runs:
            for a in LABELS:
                v = medians[(d["run"], s, a)]
                share = 100.0 * v["anon_huge_peak"] / v["peak_rss"]
                md.append(f"| {d['run']} | {s} | {a} | {v['ns_per_op']:g} | {median_text(v['peak_rss'], 'peak_rss')} | {median_text(v['anon_huge_peak'], 'anon_huge_peak')} | {share:.2f}% | {v['faults']:g} | {v['kernel_ms']:g} |")
    md += ["", "## Auto advice activation and control/learning telemetry", "", "Telemetry counts advice-wrapper attempts and submitted bytes per origin, not allocation operations. Medians are given both over all telemetry records of the arm (denominator = all M records) and over the active records only (denominator = the N of M records with a nonzero attempt count). `resident_pages` / `sampled_pages` are cumulative per-run counter increments collected by `note_group_counter` (`fetch_add`), not gauges; they are reported as raw counts with the telemetry-record count as denominator, without a derived percentage. Learning rows are per-group estimator states: `e`/`m`/`share` are before/after state pairs on the Q31 scale (denominator 2147483648); `applied`/`dropped` are monotone-counter deltas.", "", "| Arm | Records (M) | alloc attempts | alloc submitted bytes | alloc median attempts (all M) | alloc median bytes (all M) | alloc median attempts (active N of M) | alloc median bytes (active N of M) | alloc active records (N of M) | alloc active scenarios | realloc_move attempts | realloc_move submitted bytes | realloc_move median attempts (all M) | realloc_move median bytes (all M) | realloc_move median attempts (active N of M) | realloc_move median bytes (active N of M) | realloc_move active records (N of M) | realloc_move active scenario | advised_bytes_delta total | charged_bytes_delta total |", "|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|"]
    for row in act:
        md.append(f"| {row['label']} | {row['records']} | {row['alloc_attempts']} | {row['alloc_bytes']} | {row['alloc_med_attempts']:g} | {median_text(row['alloc_med_bytes'], 'peak_rss')} | {row['alloc_med_attempts_active']:g} | {median_text(row['alloc_med_bytes_active'], 'peak_rss')} | {row['alloc_active']} of {row['records']} | {row['alloc_scenarios']} | {row['rm_attempts']} | {row['rm_bytes']} | {row['rm_med_attempts_all']:g} | {median_text(row['rm_med_bytes_all'], 'peak_rss')} | {row['rm_med_attempts']:g} | {median_text(row['rm_med_bytes'], 'peak_rss')} | {row['rm_active']} of {row['records']} | {row['rm_scenarios']} | {row['advised_bytes']} | {row['charged_bytes']} |")
    md += ["", "| Arm | Request-size group | selections | premise_failures | valid_observations | invalidated_remote_reclaim | invalidated_realloc | errors | resident_pages (cumulative increment) | sampled_pages (cumulative increment) | records with applied_delta > 0 (N of M) | records with share_after < 1.0 (N of M) | records with share_after == 0 (N of M) | share before | share after (min-max) |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|"]
    for row in learning:
        md.append(f"| {row['label']} | g{row['group']} {row['range']} MiB | {row['selections']} | {row['premise_failures']} | {row['valid_observations']} | {row['invalidated_remote_reclaim']} | {row['invalidated_realloc']} | {row['errors']} | {row['resident_pages']} | {row['sampled_pages']} | {row['applied_records']} of {row['records']} | {row['reduced_records']} of {row['records']} | {row['zero_share_records']} of {row['records']} | {row['share_before']:.4f} | {row['share_after_min']:.4f}-{row['share_after_max']:.4f} |")
    md += ["", f"## Auto telemetry per run x scenario x arm ({len(cells)} cells)", "", f"Each cell is one run x scenario x Auto arm: records with `auto_telemetry` out of the loaded matrix cell (N of M, M = {REPS} repetitions), advice attempts and submitted bytes per origin (alloc-origin and realloc_move-origin rows are reported separately; both origins are included, as separate columns), control columns summed over all six request-size groups (exact columns: selections, premise_failures, valid_observations, invalidated_remote_reclaim, invalidated_realloc, errors, resident_pages, sampled_pages), and the share_after minimum-maximum across all six groups on the Q31 scale (denominator 2147483648 = 100 percent). Resident/sampled pages are cumulative counter increments, no percentage is derived. `advice.alloc.attempts` counts attempted positive advice only, not every eligible fresh reservation: a chosen no-THP control returns before the advice counter is reached, and a non-selected path whose rounded advice extent is zero also returns before it (`advise_fresh_large.rs`, control selection precedes the learned-share advice). Control selections are not expressed as a percentage of eligible blocks: controls among the eligibility denominator are not instrumented.", "", "| Run | Scenario | Arm | records with auto_telemetry (N of M) | alloc attempts | alloc submitted bytes | realloc_move attempts | realloc_move submitted bytes | selections | premise_failures | valid_observations | invalidated_remote_reclaim | invalidated_realloc | errors | resident_pages (cumulative) | sampled_pages (cumulative) | share_after min-max (Q31) |", "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cells:
        md.append(f"| {c['run']} | {c['scenario']} | {c['label']} | {c['telemetry_records']} of {c['records']} | {c['alloc_attempts']} | {c['alloc_bytes']} | {c['rm_attempts']} | {c['rm_bytes']} | {c['selections']} | {c['premise_failures']} | {c['valid_observations']} | {c['invalidated_remote_reclaim']} | {c['invalidated_realloc']} | {c['errors']} | {c['resident_pages']} | {c['sampled_pages']} | {c['share_after_min']}-{c['share_after_max']} |")
    per_run_totals = {d["run"]: sum(c["telemetry_records"] for c in cells if c["run"] == d["run"]) for d in runs}
    overall_total = sum(c["telemetry_records"] for c in cells)
    md += ["", f"Derived per-run Auto telemetry totals (asserted against the loaded matrix): " + ", ".join(f"{r} {v} records" for r, v in per_run_totals.items()) + f"; overall {overall_total} Auto telemetry records.", ""]
    md += ["", f"Telemetry is present exactly on the auto2/auto4 records ({len(SCENARIOS) * REPS} per label per run, {len(RUN_NAMES) * len(SCENARIOS) * REPS} per label total) and absent from every b/usable8/thp2/mi record; the b arm has no auto_telemetry, so there is no telemetry baseline for b (its counters are structurally absent, not zero).", ""]

    # ---- Generated report headline block ----
    def gspan(scenario, pair):
        vals = [geo(ratios[(d["run"], scenario, *pair)]) for d in runs]
        return f"{min(vals):.4f}-{max(vals):.4f}"

    def rss_span(scenario, pair):
        # RSS display helper: shows BOTH the paired per-repetition geometric
        # mean of peak_rss ratios (from computed['ratios'][..., 'rss']) and the
        # ratio of median peak_rss (from computed['rss_med']), plus the median
        # delta, per run, each explicitly named. Never fed a time ratio.
        parts = []
        for d in runs:
            pg = geo(computed["ratios"][(d["run"], scenario, *pair, "rss")])
            rm_ = computed["rss_med"][(d["run"], scenario, *pair)]
            dl_ = computed["rss_delta"][(d["run"], scenario, *pair)]
            parts.append(f"{d['run']} paired peak_rss geometric mean {pg:.4f}, ratio of median peak_rss {rm_:.4f}, median delta {dl_ / MIB:+.2f} MiB")
        return "; ".join(parts)

    def cis(scenario, pair):
        return ", ".join(fmt_ci(ratios[(d["run"], scenario, *pair)]) for d in runs)

    lines = ["### Generated measurement headline", "", "#### Design and definitions (generated from checked constants and the judge sources)", "", f"- Scenarios: `large` — log-uniform blocks of 64 KiB to 32 MiB until one GiB live, first and last byte of each block written, then {int(5000)} random replacements and free-all; `large_dense` — the same sizes, replacement count, RNG order and sample points plus one deterministic byte at the start of every 4 KiB page of each fresh block; `wild` — fifty thousand slots and one million scaled ops of replace/alloc/free/realloc plus LIFO bursts over a heavy-tailed mix (70 of 100 draws 8..256 B, 20 of 100 256 B..32 KiB, 9 of 100 32 KiB..1 MiB, 1 of 100 1..4 MiB); `phase` — `wild` whose size distribution switches every 100000 ops among 8..64 B, 1..16 KiB and 64 KiB..1 MiB; `vecgrow` — 128 chains at scale 1 of reallocs growing powers of two from 64 KiB to 32 MiB (nine growth steps per chain), every newly added 4 KiB page touched once, at most 8 chains live (a 256 MiB peak).", f"- Arms/labels: `b` — sefer, the shipped default (Large-THP Always from the 8 MiB default minimum, PayloadPrefix, Both origins); `auto2` — Auto mode, minimum 2 MiB, PayloadPrefix, Both, CAUTIOUS gradient, unlimited budget; `auto4` — the same Auto tuple at 4 MiB; `usable8` — Always at the 8 MiB default minimum with the UsablePrefix extent; `thp2` — Always at a fixed 2 MiB minimum; `mi` — mimalloc.", f"- Record dimensions: {len(LABELS)} labels × {len(SCENARIOS)} scenarios × {REPS} repetitions = {EXPECTED_RECORDS_PER_RUN} records per run; rotation `labels[(rep + scenario_index + k) % {len(LABELS)}]`, rep=1..{REPS}, scenario_index=0..{len(SCENARIOS) - 1}, k=0..{len(LABELS) - 1}; {REPS} is two full cycles of {len(LABELS)} labels, so every label takes every position exactly twice per scenario. The slot inserts `rep`/`label` with `sed`; every non-JSON line validates as `RESULT k=v`.", f"- Method: time ratios are paired geometric means with two-sided 95% Student-t intervals from {REPS} paired repetition log ratios (t = {T}, df = {REPS - 1}); no across-host pooling. The per-cell RSS owner rule is: ratio of median peak_rss <= {GUARD_RATIO} OR median delta <= {GUARD_DELTA_BYTES} bytes ({GUARD_DELTA_BYTES / MIB:.0f} MiB), per run×scenario×arm; both tests are computed on bytes and a cell violates only when both are exceeded.", "- Auto telemetry semantics: control rows are `[selections, premise_failures, valid_observations, invalidated_remote_reclaim, invalidated_realloc, errors, resident_pages, sampled_pages]` — all cumulative counter deltas, with `resident_pages`/`sampled_pages` fed through `note_group_counter` (`fetch_add`), not gauges; learning rows are `[[e_before, e_after], [m_before, m_after], [share_before, share_after], applied_delta, dropped_delta]` — estimator state pairs on the Q31 scale (denominator 2147483648) plus monotone deltas. The b arm has no auto_telemetry (structurally absent, not zero), so there is no telemetry baseline for b; telemetry exists exactly on auto2/auto4 (60 records per label per run, 180 per label over the three runs)."]
    lines += ["", f"Identity: three distinct source identities — the PR #{PR_NUMBER} arm-source branch head `{ARM_BRANCH_HEAD}` (verified in the observed origin history as the second parent of the merge below); the measurement slot HEAD `{runs[0]['head']}` parsed from `machine.txt` of every run (machine.txt is the authority for the measured HEAD, parsed at load time; it is a slot commit on top of the arm-source branch before the merge, NOT the pre-merge branch tip); and PR #{PR_NUMBER} observed MERGED into `origin/main` at merge commit `{PR_MERGE_HEAD}` (verified in the observed remote history at report time). The board provenance table above is the authoritative machine evidence."]
    lines += ["", f"Counts are over the committed raw records of the slot: {len(LABELS)} labels × {len(SCENARIOS)} scenarios × {REPS} repetitions = {EXPECTED_RECORDS_PER_RUN} records per run; {len(RUN_NAMES)} runs × {EXPECTED_RECORDS_PER_RUN} records per run = {total_records} records total. All {total_records} checksums agree within their (rep, scenario) group across all six labels; every record matches its rotation position; all decompressed bytes equal the committed `raw.sha256`/`raw.bytes` counts. Every interval is a paired 95% Student-t interval from {REPS} log ratios of one run; no across-host pooling. Ratio numerator/denominator is written `numerator/denominator`; `<1` favours the numerator."]
    lines += ["", "**Auto on the sparse `large` wave (time, numerator/denominator, geometric mean with 95% CI per run):**"]
    for arm in ("auto2", "auto4"):
        lines.append(f"- `{arm}/b`: " + cis("large", (arm, "b")) + " — wholly below 1 on every run; peak RSS shrinks on every run (both RSS metrics per run): " + rss_span("large", (arm, "b")) + ".")
    lines += ["", "**Auto on the dense `large_dense` wave (per-run interval direction derived from the numeric CIs):**"]
    CLS_TEXT = {"above": "interval wholly above 1", "contains": "interval contains 1", "below": "interval wholly below 1"}
    for arm in ("auto2", "auto4"):
        parts = []
        for d in runs:
            ci = ratios[(d["run"], "large_dense", arm, "b")]
            parts.append(f"{d['run']} {fmt_ci(ci)} — {CLS_TEXT[classify(ci)]}")
        dmax_dense = max(abs(computed["rss_delta"][(d["run"], "large_dense", arm, "b")]) for d in runs)
        verdict(dmax_dense <= 0.1 * MIB, f"large_dense {arm}/b largest absolute median RSS delta {dmax_dense} bytes above 0.1 MiB")
        lines.append(f"- `{arm}/b`: no dense time gain over `b` (the interval is never wholly below 1 in any run, asserted per run below): " + "; ".join(parts) + "; peak RSS neutral on every run (both RSS metrics per run): " + rss_span("large_dense", (arm, "b")) + f" — largest absolute median delta {dmax_dense / MIB:.3f} MiB (asserted not above 0.1 MiB).")
    lines += ["", "**Fixed-minimum references:**"]
    lines.append(f"- `large_dense` `usable8/b` " + cis("large_dense", ("usable8", "b")) + " and `thp2/b` " + cis("large_dense", ("thp2", "b")) + " — wholly below 1 on every run (the 2 MiB minimum helps the dense wave).")
    lines.append(f"- `large` `usable8/b` " + cis("large", ("usable8", "b")) + " and `thp2/b` " + cis("large", ("thp2", "b")) + " — wholly above 1 on every run, and both arms violate the per-cell RSS owner rule on `large` in every run (both RSS metrics per run, `usable8/b` first then `thp2/b`: " + rss_span("large", ("usable8", "b")) + "; " + rss_span("large", ("thp2", "b")) + ").")
    lines.append(f"- `wild` `thp2/b` violates the rule in every run on the boundary (both RSS metrics per run): " + rss_span("wild", ("thp2", "b")) + " — each median delta just above the 64 MiB threshold arm.")
    lines.append(f"- `wild` `auto2/b`: time " + cis("wild", ("auto2", "b")) + " — run1 contains 1 while run2 (AMD EPYC 9V45) and the Intel host run (run3) are both wholly above 1, run3 highlighted: " + fmt_ci(ratios[("run3", "wild", "auto2", "b")]) + "; peak RSS above the ratio threshold but inside the 64 MiB delta arm in every run, so the guard passes there via the delta alternative alone (both RSS metrics per run): " + rss_span("wild", ("auto2", "b")) + ".")
    lines += ["", "**Dense `large_dense` against mimalloc (numerator/denominator, geometric mean over runs):**"]
    for arm in ("b", "auto2", "auto4", "usable8", "thp2"):
        lines.append(f"- `{arm}/mi`: " + gspan("large_dense", (arm, "mi")) + " — wholly above 1 in every run and above the owner's ratio threshold on every run (P353 context); no tested Sefer arm reaches mimalloc on the dense wave.")
    lines += ["", "**Other scenarios (geometric means over runs):**"]
    lines.append(f"- `wild`: all Sefer arms vs `b` stay within " + ", ".join(f"{arm}/b {gspan('wild', (arm, 'b'))}" for arm in ("auto4", "usable8", "thp2")) + "; `b/mi` " + gspan("wild", ("b", "mi")) + ".")
    lines.append(f"- `phase`: every tested pair stays within a few percent of 1 — " + ", ".join(f"{'/'.join(p)} {gspan('phase', p)}" for p in (("auto2", "b"), ("auto4", "b"), ("usable8", "b"), ("thp2", "b"), ("b", "mi"))) + ".")
    lines.append(f"- `vecgrow`: `auto2/b` " + cis("vecgrow", ("auto2", "b")) + ", `auto4/b` " + cis("vecgrow", ("auto4", "b")) + ", `usable8/b` " + cis("vecgrow", ("usable8", "b")) + ", `thp2/b` " + cis("vecgrow", ("thp2", "b")) + ", `b/mi` " + cis("vecgrow", ("b", "mi")) + ".")
    lines += ["", "**Memory and page faults (medians over the 12 repetitions of each run):**"]
    for s in MEDIAN_SCENARIOS:
        parts = []
        for arm in LABELS:
            vals = [medians[(d["run"], s, arm)] for d in runs]
            share = 100.0 * statistics.median(v["anon_huge_peak"] for v in vals) / statistics.median(v["peak_rss"] for v in vals)
            parts.append(f"{arm} peak_rss {min(v['peak_rss'] for v in vals) / MIB:.1f}-{max(v['peak_rss'] for v in vals) / MIB:.1f} MiB (anon-huge share of peak_rss on the run-median pair {share:.1f}%, numerator " + f"{int(statistics.median(v['anon_huge_peak'] for v in vals))}" + " bytes over denominator " + f"{int(statistics.median(v['peak_rss'] for v in vals))}" + " bytes; faults " + f"{min(v['faults'] for v in vals):.0f}-{max(v['faults'] for v in vals):.0f}" + "; kernel_ms " + f"{min(v['kernel_ms'] for v in vals):.0f}-{max(v['kernel_ms'] for v in vals):.0f}" + ")")
        lines.append(f"- `{s}`: " + "; ".join(parts) + ".")
    lines += ["", "**Auto activation, controls and learning (per arm, totals over the slot):**"]
    for row in act:
        lines.append(f"- `{row['label']}`: alloc-origin advice attempts {row['alloc_attempts']} ({row['alloc_bytes']} submitted bytes; active records {row['alloc_active']} of {row['records']}, scenarios `{row['alloc_scenarios']}`; median attempts {row['alloc_med_attempts']:g} and median submitted bytes {median_text(row['alloc_med_bytes'], 'peak_rss')} over all {row['records']} records, median attempts {row['alloc_med_attempts_active']:g} and median submitted bytes {median_text(row['alloc_med_bytes_active'], 'peak_rss')} over the {row['alloc_active']} active records); realloc-move attempts {row['rm_attempts']} ({row['rm_bytes']} submitted bytes; active records {row['rm_active']} of {row['records']}, scenario `{row['rm_scenarios']}`; median attempts {row['rm_med_attempts_all']:g} and median bytes {median_text(row['rm_med_bytes_all'], 'peak_rss')} over all {row['records']} records, median attempts {row['rm_med_attempts']:g} and median bytes {median_text(row['rm_med_bytes'], 'peak_rss')} over the {row['rm_active']} active records); `advised_bytes_delta` total {row['advised_bytes']}, median {median_text(row['advised_med_bytes'], 'peak_rss')} per record; `charged_bytes_delta` total {row['charged_bytes']}.")
    for row in learning:
        lines.append(f"- `{row['label']}` group {row['group']} ({row['range']} MiB): selections {row['selections']}, premise failures {row['premise_failures']}, valid observations {row['valid_observations']}, invalidated remote-reclaim {row['invalidated_remote_reclaim']}, invalidated realloc {row['invalidated_realloc']}, errors {row['errors']}; resident_pages cumulative increment {row['resident_pages']} and sampled_pages cumulative increment {row['sampled_pages']} (counters, not gauges; raw counts over the {row['records']} telemetry records, no derived percentage); records with `applied_delta > 0` {row['applied_records']} of {row['records']}, records with share_after < 1.0 {row['reduced_records']} of {row['records']}, records with share_after == 0 {row['zero_share_records']} of {row['records']}; learning share before {row['share_before']:.4f}, after {row['share_after_min']:.4f}-{row['share_after_max']:.4f} (Q31 denominator {Q31}).")
    # Classified interpretations: every line carries an explicit
    # measured / code-derived / hypothesis label and only cites numbers already
    # computed above or source facts.
    def dense_med(label, measure):
        vals = [statistics.median(lookup_of(d)[(rep, "large_dense", label)][measure] for rep in range(1, REPS + 1)) for d in runs]
        return min(vals), max(vals)

    # Fixed-minimum direction support, per run: the two fixed-minimum arms must
    # carry the highest observed anon_huge_peak/peak_rss share among the Sefer
    # arms in every run (association observed on medians, not causation).
    for d in runs:
        shares = {a: medians[(d["run"], "large_dense", a)]["anon_huge_peak"] / medians[(d["run"], "large_dense", a)]["peak_rss"] for a in LABELS}
        for arm in ("usable8", "thp2"):
            for other in ("b", "auto2", "auto4"):
                verdict(shares[arm] > shares[other], f"large_dense {arm} anon-huge share not above {other} in {d['run']}")
            verdict(shares[arm] < shares["mi"], f"large_dense {arm} anon-huge share not below mi in {d['run']} ({shares[arm]:.4f} vs {shares['mi']:.4f})")
        # Within the fixed arms and among the Sefer arms (not comparing to mi
        # for the 'among Sefer' claim): usable8 is the highest Sefer-arm share,
        # thp2 sits below usable8 but above b and both Auto arms.
        verdict(shares["usable8"] > shares["thp2"], f"large_dense usable8 anon-huge share not above thp2 in {d['run']} ({shares['usable8']:.4f} vs {shares['thp2']:.4f})")
        for other in ("b", "auto2", "auto4", "thp2"):
            verdict(shares["usable8"] > shares[other], f"large_dense usable8 anon-huge share not the highest Sefer-arm share above {other} in {d['run']}")
        for arm in ("usable8", "thp2"):
            for other in ("b", "auto2", "auto4"):
                for m in ("faults", "kernel_ms"):
                    verdict(medians[(d["run"], "large_dense", arm)][m] < medians[(d["run"], "large_dense", other)][m], f"large_dense {arm} median {m} not below {other} in {d['run']}")
        for other in ("b", "auto4", "usable8", "thp2"):
            verdict(medians[(d["run"], "large_dense", "auto2")]["faults"] > medians[(d["run"], "large_dense", other)]["faults"], f"large_dense auto2 median faults not above {other} in {d['run']}")
    fault_parts = []
    for a in LABELS:
        f0, f1 = dense_med(a, "faults")
        k0, k1 = dense_med(a, "kernel_ms")
        a0 = int(dense_med(a, "anon_huge_peak")[0])
        p0 = int(dense_med(a, "peak_rss")[0])
        fault_parts.append(f"{a} faults median {f0:.0f}-{f1:.0f} across runs, kernel_ms median {k0:.0f}-{k1:.0f}, anon_huge/peak_rss share {100.0 * a0 / p0:.2f}% (numerator median anon_huge_peak {a0} bytes, denominator median peak_rss {p0} bytes)")
    lines += ["", "**Classified interpretations (generated):**"]
    lines.append(f"- [Measured] On `large_dense` (per-run medians over {REPS} repetitions): " + "; ".join(fault_parts) + ".")
    shares_line = "; ".join(f"{d['run']} " + ", ".join(f"{a} {100.0 * medians[(d['run'], 'large_dense', a)]['anon_huge_peak'] / medians[(d['run'], 'large_dense', a)]['peak_rss']:.2f}%" for a in ("b", "auto2", "auto4", "usable8", "thp2", "mi")) for d in runs)
    lines.append("- [Measured] On `large_dense` anon_huge_peak/peak_rss shares (numerator median anon_huge_peak bytes, denominator median peak_rss bytes, per run): " + shares_line + " — `usable8` and `thp2` carry a higher observed share than `b` and both Auto arms but a lower observed share than `mi` in every run; `usable8` carries the highest observed share among the Sefer arms and `thp2` sits below `usable8` but above `b` and both Auto arms (all asserted per run in the checker; observed association between medians, not a causal claim; anon_huge_peak is an observed resident huge-page byte peak, not a measure of advised bytes); the fixed-minimum arms show the lower fault medians and kernel medians of the Sefer arms, and `auto2` carries the highest fault median among the Sefer arms in every run (direction asserted per run in the checker).")
    lines.append("- [Measured] Auto learning share is scenario-dependent, computed per scenario (not from slot-wide min/max): on `large_dense` every Auto telemetry record ends with share_after at the initial full state for every selections-bearing group - " + "; ".join(f"{r['label']} g{r['group']}: {r['full_records']} of {r['records']} dense records at share_after == {Q31}" for r in dense_learn) + " - while on `large` the final share is reduced for every record in groups 1-2 and constant: " + "; ".join(f"{r['label']} g{r['group']} large-only final share {r['final_min']:.4f} in {r['reduced_records']} of {r['records']} records" for r in large_learn if r["group"] in (1, 2)) + "; group 3 has no selections-bearing large records in this slot (no reduction to report).")
    lines.append("- [Measured] `usable8/b` and `thp2/b` on `large_dense` are wholly below 1 in every run; percent less time per run = (base ns_per_op paired geometric mean − arm paired geometric mean) / base paired geometric mean: " + ", ".join(f"{d['run']} usable8 {100.0 * (1.0 - geo(computed['ratios'][(d['run'], 'large_dense', 'usable8', 'b')])):.2f}% (ratio {fmt_ci(computed['ratios'][(d['run'], 'large_dense', 'usable8', 'b')])}), thp2 {100.0 * (1.0 - geo(computed['ratios'][(d['run'], 'large_dense', 'thp2', 'b')])):.2f}% (ratio {fmt_ci(computed['ratios'][(d['run'], 'large_dense', 'thp2', 'b')])})" for d in runs) + " (numerator: base minus arm geomean of the 12 paired ns_per_op ratios; denominator: base geomean).")
    best = min(((d["run"], a, geo(computed["ratios"][(d["run"], "large_dense", a, "mi")])) for d in runs for a in ("b", "auto2", "auto4", "usable8", "thp2")), key=lambda t: t[2])
    lines.append(f"- [Measured] The best `large_dense` sefer/mimalloc point estimate across all Sefer arms and runs is {best[0]} {best[1]}/mi at {best[2]:.4f}; no Sefer arm reaches the owner threshold of {GUARD_RATIO} on any run (each arm/mi pair is wholly above 1 in every run).")
    lines.append("- [Code-derived] Source claim (no line numbers): in `advise_fresh_large.rs` under Auto, an eligible fresh reservation must first pass the origin filter, then the Off pin and the minimum gate (`request_size >= tuple.min_bytes`), then `ThpAdvice::eligible`, before the deterministic selector `ThpRuntime::next_control` may pick it as a no-THP control; only the pinned controls attempt `MADV_NOHUGEPAGE`, and only owner-free releases of such pinned controls can become valid observations feeding the per-group estimator (`crates/core/sefer-policy/src/policy/large_thp_runtime/`, `large_thp_cadence.rs`, `large_thp_request_group.rs`). Consequently `advice.alloc.attempts` counts attempted positive advice only, not every eligible fresh reservation: a chosen control returns before the advice counter, and a non-selected path with a zero rounded advice extent also returns before it.")
    lines.append("- [Hypothesis] That requests below the Auto minimum do not receive huge-page backing is NOT tested here: no per-size-class page-backing denominator was collected in this slot; explicitly unmeasured.")
    lines.append("- [Hypothesis] That Auto no-THP controls explain the elevated `auto2` dense fault median relative to `b` is NOT isolated: the slot has no per-record control-to-fault linkage, so no causal claim is made.")
    lines.append("- [Hypothesis] The Auto dense time excess over `b` (smallest on the slowest-host run, whose interval contains 1) is not attributed to a mechanism in this measurement; explicitly unmeasured.")
    lines += ["", "**Documentation recommendations (generated, tagged):**"]
    lines.append(f"- [Measured] Document that the Auto mode and the UsablePrefix extent are opt-in process-wide configuration settings (the first explicit config to be materialised publishes the process tuple; Auto is not a per-allocation-site setting), that the shipped default is unchanged, and attach exactly the numbers of this block (dense ratios, guard outcomes, activation counts) as the evidence.")
    lines.append("- [Measured] Document Auto's learning as scenario-sensitive: full advised share retained on the dense wave, reduced share learned on the sparse wave (numbers above), with the caveat that short-lived processes may not accumulate observations.")
    lines.append("- [Code-derived] Document the Auto eligibility order (origin filter, Off pin, minimum gate, eligibility) and the control/valid-observation lifecycle as source behavior, citing the modules named above rather than measured effects; the underlying mechanism and the applicability of these knobs outside this G1 harness (other integration paths, non-G1 configurations) are NOT yet verified and must be marked hypothesis/code-derived, not measured fact.")
    lines.append("- [Hypothesis] Mechanism attribution and non-G1 applicability are not yet verified in this slot: no mechanism isolation and no measurement outside the G1 judge harness was performed, so any such documentation must be framed as hypothesis or code-derived source behavior.")
    lines.append("- [Hypothesis] Do not document any sub-minimum backing guarantee or control-count/fault causation: both are unmeasured here; if documented at all, frame as open questions.")
    guard_total = len(RUN_NAMES) * len(SCENARIOS) * len(GUARD_ARMS)
    guard_viol = sum(1 for d in runs for s in SCENARIOS for a in GUARD_ARMS
                     if computed["rss_med"][(d["run"], s, a, "b")] > GUARD_RATIO and computed["rss_delta"][(d["run"], s, a, "b")] > GUARD_DELTA_BYTES)
    per_run_totals = {d["run"]: sum(c["telemetry_records"] for c in cells if c["run"] == d["run"]) for d in runs}
    overall_total = sum(c["telemetry_records"] for c in cells)
    lines += ["", f"**Auto telemetry per run x scenario x arm ({len(cells)} cells, full generated table in the board; per-run totals derived and asserted: " + ", ".join(f"{r} {v}" for r, v in per_run_totals.items()) + f"; overall {overall_total}):** each cell reports records with `auto_telemetry` N of M from the loaded matrix, alloc-origin and realloc_move-origin advice attempts and submitted bytes as separate columns, the exact control columns (selections, premise_failures, valid_observations, invalidated_remote_reclaim, invalidated_realloc, errors, resident_pages, sampled_pages) summed over all six groups, cumulative resident/sampled page increments (no derived percentage), and the share_after minimum-maximum across groups on the Q31 scale (2147483648 = 100 percent). `advice.alloc.attempts` counts attempted positive advice only, not every eligible fresh reservation: chosen controls return before the counter, and non-selected paths with a zero rounded advice extent return before it (control selection precedes the learned-share advice in `advise_fresh_large.rs`). Control selections are not labeled as a percentage of eligible blocks: controls among the eligibility denominator are not instrumented. The b arm has no `auto_telemetry` (structurally absent, not a zero baseline).", ""]
    lines += ["", "**Per-cell RSS owner guard outcome** (rule: median peak-RSS ratio <= 1.10 OR median delta <= 64 MiB, per run×scenario×arm against `b` only, not against `mi`; full table above): violates in " + f"{guard_viol} of the {guard_total} guard cells (derived arithmetically from every cell, verified equal to the asserted per-run fail set replicated over the runs)" + " — `usable8/b` and `thp2/b` on `large` and `thp2/b` on `wild`, each in every run; every Auto cell passes, `wild auto2/b` via the delta arm alone.", "", f"Source integrity: {len(RUN_NAMES)} of {len(RUN_NAMES)} runs decompress to exactly the committed digests and byte counts; log SHA256 values and binary SHA256 values are in the provenance table above (exact strings).", ""]
    dense_learn = scenario_learning(runs, "large_dense")
    large_learn = scenario_learning(runs, "large")
    return "\n".join(md), "\n".join(lines), computed, act, learning, dense_learn, large_learn, cells


def replace_headline_block(report_text, block):
    require(report_text.count(BOARD_BEGIN) == 1 and report_text.count(BOARD_END) == 1, "report markers must each occur exactly once")
    start = report_text.index(BOARD_BEGIN)
    end = report_text.index(BOARD_END)
    require(start < end, "report markers are out of order")
    after_begin = start + len(BOARD_BEGIN)
    interior = report_text[after_begin:end]
    require(interior.startswith("\n") or interior.startswith("\r\n"), "report marker block must start on a new line")
    newline = "\r\n" if interior.startswith("\r\n") else "\n"
    require(interior.endswith(newline), "report marker block must end on a new line")
    return report_text[:after_begin] + newline + block.replace("\n", newline) + newline + report_text[end:]


def check_headline_block(report_text, block):
    expected = replace_headline_block(report_text, block)
    require(report_text.encode("utf-8") == expected.encode("utf-8"), "report generated headline block differs")


# Narrative checks: prose outside the markers must stay measurement-free. All
# numbers, percentages and direction claims live in the generated block; the
# narrative is qualitative prose plus digit-free identity tokens and fenced
# reproduce commands.
NARRATIVE_ALLOW_TOKENS = (
    # digit-bearing identity/path tokens that cannot be avoided in prose
    "docs/perf/p358/p358_board.py", "docs/perf/p358/p358_board.md", "docs/perf/p358/p358_board.csv",
    "P358_G1_AUTO_USABLE_PREFIX.md", "p358_board.py", "p358_board.md", "p358_board.csv",
    "P358", "P353", "p358", "p350", "p353", "g1_wild_judge", "SHA-256", "G1", "p358_slot_auto.yml", "g1-leafpool-paired.yml",
)
NARRATIVE_FORBIDDEN_PHRASES = (
    "wholly above", "wholly below", "faster than", "slower than",
    "tradeoff", "confirmed", "regression", "improve", "outperform",
    "beats", "worse", "better than", "at most", "at least",
)


def check_report_narrative(report_text):
    require(report_text.count(BOARD_BEGIN) == 1 and report_text.count(BOARD_END) == 1, "report markers must each occur exactly once")
    start = report_text.index(BOARD_BEGIN)
    end = report_text.index(BOARD_END)
    narrative = report_text[:start] + report_text[end + len(BOARD_END):]
    low = narrative.lower()
    for lit in ("measurement only", "every measured number behind these statements lives in the generated block", "per-cell rss owner rule", "generated block"):
        require(lit in low, f"report narrative missing required literal: {lit!r}")
    for lit in NARRATIVE_FORBIDDEN_PHRASES:
        require(lit not in low, f"report narrative contains forbidden direction phrase: {lit!r}")
    # Identity drift guard: three distinct source identities must be stated —
    # the arm-source branch head, the machine.txt slot HEAD (not the branch
    # tip), and the observed origin/main merge — with the merged status stated
    # and no unmerged claim.
    require("observed merged into the main branch" in low, "report narrative missing the required merged-PR status literal")
    for lit in ("arm-source branch head", "machine.txt is the authority for the measured head", "slot commit on top of the arm branch"):
        require(lit in low, f"report narrative missing required identity literal: {lit!r}")
    for lit in ("not merged", "unmerged", "awaiting merge", "pending merge", "pre-merge branch tip"):
        require(lit not in low, f"report narrative contains outdated identity phrase: {lit!r}")
    # Strip fenced code blocks (reproduce commands) and the allowlisted
    # identity/path tokens, then reject ANY remaining digit.
    unfenced = re.sub(r"```.*?```", "", narrative, flags=re.DOTALL)
    cleaned = unfenced
    for lit in NARRATIVE_ALLOW_TOKENS:
        cleaned = cleaned.replace(lit, "")
    hits = sorted(set(re.findall(r"\d+", cleaned)))
    require(not hits, f"report narrative contains digits outside the generated block (and outside allowed identity tokens/fenced commands): {hits}")
    for pattern, what in (
        (r"\b\d+(?:\.\d+)?\s*[x×]\s*(?:faster|slower|smaller|larger)", "direction claim"),
        (r"\b(?:faster|slower|smaller|larger|higher|lower)\s+than\b", "comparative direction claim"),
        (r"\b\d+(?:\.\d+)?\s*(?:%|percent)", "percentage value"),
    ):
        hits = sorted(set(re.findall(pattern, unfenced, flags=re.IGNORECASE)))
        require(not hits, f"report narrative contains {what} outside the generated block: {hits}")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        md, headline, computed, act, learning, dense_learn, large_learn, cells = render()
        outputs = {BASE / "p358_board.md": md}
        out = io.StringIO(newline="")
        w = csv.writer(out, lineterminator="\n")
        w.writerow(("record_type", "run", "host", "head", "run_id", "binary_sha256", "raw_sha256", "raw_bytes", "raw_gzip_bytes", "scenario", "numerator", "denominator", "measure", "geometric_mean", "ci_low", "ci_high", "unit", "label", "median", "value", "records"))
        for d in RUN_NAMES:
            run = next(x for x in load() if x["run"] == d)
            for s in SCENARIOS:
                for num_, den in TIME_PAIRS:
                    g, lo, hi = computed["ratios"][(d, s, num_, den)]
                    w.writerow(("ratio_time", d, run["host"], run["head"], run["id"], run["binary"], run["rawsha"], run["rawbytes"], run["rawgzbytes"], s, num_, den, "ns_per_op", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", ""))
                for num_, den in RSS_PAIRS:
                    g, lo, hi = computed["ratios"][(d, s, num_, den, "rss")]
                    w.writerow(("ratio_rss", d, run["host"], run["head"], run["id"], run["binary"], run["rawsha"], run["rawbytes"], run["rawgzbytes"], s, num_, den, "peak_rss", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", ""))
                    # The owner guard is defined only against the default arm b;
                    # rss_guard rows exist exactly for the denominator == b cells.
                    if den == "b":
                        rm_ = computed["rss_med"][(d, s, num_, den)]
                        dl_ = computed["rss_delta"][(d, s, num_, den)]
                        status = "violates" if rm_ > GUARD_RATIO and dl_ > GUARD_DELTA_BYTES else "within"
                        w.writerow(("rss_guard", d, run["host"], run["head"], run["id"], run["binary"], run["rawsha"], run["rawbytes"], run["rawgzbytes"], s, num_, den, "peak_rss_median", f"{rm_:.9f}", "", "", "ratio", "", "", dl_, status))
            for s in MEDIAN_SCENARIOS:
                for a in LABELS:
                    for measure, value in computed["medians"][(d, s, a)].items():
                        unit = {"ns_per_op": "ns/op", "peak_rss": "bytes", "anon_huge_peak": "bytes", "faults": "count", "kernel_ms": "ms"}[measure]
                        w.writerow(("median", d, run["host"], run["head"], run["id"], run["binary"], run["rawsha"], run["rawbytes"], run["rawgzbytes"], s, "", "", measure, "", "", "", unit, a, median_text(value, measure), "", ""))
        for row in act:
            for measure, value, med_all, med_act, denom in (
                ("alloc_attempts", row["alloc_attempts"], row["alloc_med_attempts"], row["alloc_med_attempts_active"], f"{row['alloc_active']} of {row['records']}"),
                ("alloc_bytes", row["alloc_bytes"], row["alloc_med_bytes"], row["alloc_med_bytes_active"], f"{row['alloc_active']} of {row['records']}"),
                ("rm_attempts", row["rm_attempts"], row["rm_med_attempts_all"], row["rm_med_attempts"], f"{row['rm_active']} of {row['records']}"),
                ("rm_bytes", row["rm_bytes"], row["rm_med_bytes_all"], row["rm_med_bytes"], f"{row['rm_active']} of {row['records']}"),
                ("advised_bytes_delta_total", row["advised_bytes"], row["advised_med_bytes"], "", row["records"]),
            ):
                w.writerow(("activation", "all", "", "", "", "", "", "", "", row["alloc_scenarios"], "", "", measure, "", "", "", "attempts/bytes", row["label"], med_all, value, f"{denom} (median_all={med_all}, median_active={med_act})"))
        for row in dense_learn + large_learn:
            w.writerow(("learning_scenario", "all", "", "", "", "", "", "", "", f"{row['scenario']}/group{row['group']}", "", "", "share_final", f"{row['final_min']:.9f}", f"{row['final_max']:.9f}", "", "Q31", row["label"], "", row["full_records"], f"full {row['full_records']} of {row['records']}; reduced {row['reduced_records']} of {row['records']}; zero {row['zero_records']} of {row['records']}"))
        for row in learning:
            w.writerow(("learning", "all", "", "", "", "", "", "", "", f"group{row['group']}", "", "", "share", f"{row['share_before']:.9f}", f"{row['share_after_min']:.9f}", f"{row['share_after_max']:.9f}", "Q31", row["label"], "", row["valid_observations"], f"applied {row['applied_records']} of {row['records']}; reduced {row['reduced_records']} of {row['records']}; zero_share {row['zero_share_records']} of {row['records']}; selections={row['selections']}; premise_failures={row['premise_failures']}; invalidated_remote_reclaim={row['invalidated_remote_reclaim']}; invalidated_realloc={row['invalidated_realloc']}; errors={row['errors']}; resident_pages={row['resident_pages']}; sampled_pages={row['sampled_pages']} (cumulative increments over {row['records']} telemetry records)"))
        for c in cells:
            w.writerow(("auto_telemetry_cell", c["run"], "", "", "", "", "", "", "", c["scenario"], "", "", "telemetry", "", f"{c['share_after_min']}", f"{c['share_after_max']}", "Q31", c["label"], "", c["telemetry_records"], f"records with auto_telemetry {c['telemetry_records']} of {c['records']}; alloc attempts {c['alloc_attempts']} bytes {c['alloc_bytes']}; realloc_move attempts {c['rm_attempts']} bytes {c['rm_bytes']}; selections={c['selections']}; premise_failures={c['premise_failures']}; valid_observations={c['valid_observations']}; invalidated_remote_reclaim={c['invalidated_remote_reclaim']}; invalidated_realloc={c['invalidated_realloc']}; errors={c['errors']}; resident_pages={c['resident_pages']}; sampled_pages={c['sampled_pages']}"))
        outputs[BASE / "p358_board.csv"] = out.getvalue()
        report_text = REPORT.read_text(encoding="utf-8")
        check_report_narrative(report_text)
        if args.write:
            outputs[REPORT] = replace_headline_block(report_text, headline)
        else:
            check_headline_block(report_text, headline)
        if args.write:
            for path, text in outputs.items():
                path.write_text(text, encoding="utf-8", newline="")
            print("wrote p358_board.md, p358_board.csv, and report headline block")
        else:
            stale = [p.name for p, text in outputs.items() if p != REPORT and (not p.exists() or p.read_bytes() != text.encode("utf-8"))]
            if stale:
                raise ValueError("generated output differs: " + ", ".join(stale))
            print("p358_board.md, p358_board.csv, and report headline block are current")
    except Exception as exc:
        print(f"p358_board: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
