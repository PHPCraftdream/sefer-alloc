#!/usr/bin/env python3
"""Build and verify the cargo-free P353 raw-data board (two slots, six runs)."""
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
REPORT = BASE.parent / "P353_G1_HUGE_PAGE_CONTROLS.md"
BOARD_BEGIN = "<!-- board:begin -->"
BOARD_END = "<!-- board:end -->"
SCENARIOS = ("grow64", "grow1k", "growmix", "regrow", "wild", "phase", "large", "large_dense", "vecgrow")
MEDIAN_SCENARIOS = ("large", "large_dense", "vecgrow")
GRADIENT = "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, curve: Linear }"
HEX = re.compile(r"[0-9a-f]{64}")
CONFIG_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient", "extent", "origins")
LEGACY_CONFIG_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient")
CONFIG_CONFLICT_DELTA_KEYS = ("config_conflicts_delta", "tuple_conflicts_delta")
CONFIG_DELTA_KEYS = ("config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta")
RUN_NAMES = ("run1", "run2", "run3")
SLOT_NAMES = ("ctl", "thp")
MIB = 1024 * 1024
GUARD_RATIO = 1.10
GUARD_DELTA_BYTES = 64 * MIB
# vecgrow rm1/b point estimates observed in [0.9700, 1.0048]; widest lower CI bound 0.9446.
RM1_VECGROW_POINT_RANGE = (0.970, 1.005)
RM1_VECGROW_MIN_LO_CI_RANGE = (0.944, 0.946)
OFF_VECGROW_RANGE = (1.55, 1.80)
# thp-slot dense noadv/b: 2.123 on AMD EPYC 9V45 (run1) mirrors the ctl-slot dense
# regression; the Intel hosts (6975P-C run2, 8573C run3) are 1.635/1.685. Range covers
# the observed min/max [1.635, 2.123] with a narrow margin on both ends.
THP_DENSE_NOADV_RANGE = (1.60, 2.15)
LARGE_RSS_SHRINK_RANGE = (0.070, 0.075)
DENSE_RSS_NEUTRAL_RANGE = (0.999, 1.001)
NOADV_DENSE_KERNEL_MS_MIN = 760
EXPECTED_RECORDS_PER_RUN = 648
# Repetitions per (scenario, label) cell; verified against the loaded records, never assumed.
REPS = 12
EXPECTED_TELEMETRY_ABSENT = 2592
# RSS owner rule per cell (run×scenario×arm), evaluated on the per-cell median
# peak RSS (numerator median / denominator median, delta = median num - median den;
# negative deltas satisfy the delta arm without abs()): ratio <= 1.10 OR delta <= 64 MiB.
# Cells where both conditions are exceeded (negative guard status, asserted on every run):
GUARD_FAIL_CELLS = {("large", "thp2"), ("large", "thp4"), ("wild", "thp2")}

# Slot definitions: source identities are verified against machine.txt, never assumed.
SLOTS = (
    {
        "name": "ctl",
        "dir": "slot_ctl",
        "runs": ("run1", "run2", "run3"),
        "run_ids": ("48165508354", "48165521426", "48165534939"),
        "hosts": ("AMD EPYC 9V74 80-Core Processor", "AMD EPYC 7763 64-Core Processor", "AMD EPYC 7763 64-Core Processor"),
        "head": "c5525ad95ea279458cbb604810503f9acf10c5fd",
        "labels": ("b", "noadv", "off", "rm1", "ctl", "mi"),
        "arms": {"b": "sefer", "noadv": "sefer_noadv", "off": "sefer_off", "rm1": "sefer_rm1", "ctl": "sefer", "mi": "mi"},
        "telem_labels": ("noadv", "off", "rm1"),
        "config_labels": ("noadv", "off", "rm1"),
        "time_pairs": (("noadv", "b"), ("off", "b"), ("rm1", "b"), ("ctl", "b"), ("b", "mi"), ("noadv", "mi"), ("off", "mi")),
        "rss_pairs": (("noadv", "b"), ("off", "b"), ("rm1", "b")),
    },
    {
        "name": "thp",
        "dir": "slot_thp",
        "runs": ("run1", "run2", "run3"),
        "run_ids": ("48167089135", "48167104842", "48167117390"),
        "hosts": ("AMD EPYC 9V45 96-Core Processor", "Intel(R) Xeon(R) 6975P-C", "INTEL(R) XEON(R) PLATINUM 8573C"),
        "head": "48588ea9c577f027734a3cb9a36376b46d817d1e",
        "labels": ("b", "thp2", "thp4", "noadv", "ctl", "mi"),
        "arms": {"b": "sefer", "thp2": "sefer_thp2", "thp4": "sefer_thp4", "noadv": "sefer_noadv", "ctl": "sefer", "mi": "mi"},
        "telem_labels": ("noadv",),
        "config_labels": ("noadv", "thp2", "thp4"),
        "time_pairs": (("thp2", "b"), ("thp4", "b"), ("noadv", "b"), ("ctl", "b"), ("b", "mi"), ("thp2", "mi"), ("thp4", "mi")),
        "rss_pairs": (("thp2", "b"), ("thp4", "b"), ("noadv", "b")),
    },
)
T = 2.201


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verdict(ok, message):
    # Verdict assertions are real assertions (documented performance verdicts),
    # separate from require(), which stays reserved for schema/data validation.
    assert ok, f"verdict: {message}"


def read_scalar(path):
    return path.read_text(encoding="ascii").strip()


def expected_config(label):
    if label == "noadv":
        return {"mode": "Always", "min_bytes": 8388608, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "ReallocMoveOnly"}, CONFIG_KEYS
    if label == "off":
        return {"mode": "Off", "min_bytes": 8388608, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "Both"}, CONFIG_KEYS
    if label == "rm1":
        return {"mode": "Always", "min_bytes": 1048576, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "ReallocMoveOnly"}, CONFIG_KEYS
    if label == "thp2":
        return {"mode": "Always", "min_bytes": 2097152, "budget_bytes": 0, "gradient": GRADIENT}, LEGACY_CONFIG_KEYS
    if label == "thp4":
        return {"mode": "Always", "min_bytes": 4194304, "budget_bytes": 0, "gradient": GRADIENT}, LEGACY_CONFIG_KEYS
    raise ValueError(f"no config for {label}")


def validate_record(slot, r, where):
    required = ("rep", "label", "scenario", "arm", "seed", "scale", "checksum", "ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms")
    require(all(k in r for k in required), f"{where}: missing required field")
    require(type(r["checksum"]) is int, f"{where}: checksum must be an exact int (bool/null rejected)")
    require(type(r["rep"]) is int and 1 <= r["rep"] <= REPS, f"{where}: invalid rep")
    require(r["label"] in slot["labels"] and r["scenario"] in SCENARIOS, f"{where}: invalid label/scenario")
    require(r["arm"] == slot["arms"][r["label"]], f"{where}: label/arm mismatch")
    require(r["seed"] == 1 and r["scale"] == 1, f"{where}: seed/scale mismatch")
    for k in ("ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms"):
        require(type(r[k]) in (int, float) and math.isfinite(r[k]) and r[k] >= 0, f"{where}: invalid {k}")
    require(r["ns_per_op"] > 0 and r["peak_rss"] > 0, f"{where}: nonpositive measurement")
    require(r.get("config_conflicts") == 0, f"{where}: config conflicts nonzero")
    if r["label"] in slot["config_labels"]:
        require("thp_config" in r, f"{where}: config missing")
        cfg = r["thp_config"]
        require(isinstance(cfg, dict) and all(k in cfg for k in ("requested", "resolved", "process")), f"{where}: malformed thp_config")
        expected, keys = expected_config(r["label"])
        for level in ("requested", "resolved", "process"):
            v = cfg[level]
            require(isinstance(v, dict) and tuple(v.keys()) == keys, f"{where}: {level} config keys/order mismatch")
            require(v == expected, f"{where}: {level} config mismatch")
        require(cfg["requested"] == cfg["resolved"] == cfg["process"], f"{where}: requested/resolved/process not exact equal")
        for k in CONFIG_DELTA_KEYS:
            require(k in cfg and type(cfg[k]) is int, f"{where}: {k} missing/non-int")
        for k in CONFIG_CONFLICT_DELTA_KEYS:
            require(cfg[k] == 0, f"{where}: {k} nonzero")
    else:
        require("thp_config" not in r, f"{where}: unexpected thp_config")
    if r["label"] in slot["telem_labels"]:
        require("fresh_advice_telemetry" in r, f"{where}: telemetry missing")
        tele = r["fresh_advice_telemetry"]
        require(isinstance(tele, dict) and all(k in tele for k in ("alloc", "realloc_move")), f"{where}: malformed telemetry")
        for key in ("alloc", "realloc_move"):
            v = tele[key]
            require(isinstance(v, dict) and type(v.get("attempts")) is int and type(v.get("submitted_bytes")) is int and v["attempts"] >= 0 and v["submitted_bytes"] >= 0, f"{where}: invalid {key} telemetry")
        require(tele["alloc"]["attempts"] == 0, f"{where}: alloc attempts must be zero")
        if r["label"] == "off":
            require(tele["realloc_move"]["attempts"] == 0 and tele["realloc_move"]["submitted_bytes"] == 0, f"{where}: off realloc_move attempts/bytes must be zero")
            require(tele["alloc"]["submitted_bytes"] == 0, f"{where}: off alloc submitted_bytes must be zero")
        if r["label"] in ("noadv", "rm1"):
            if r["scenario"] == "vecgrow":
                require(tele["realloc_move"]["attempts"] > 0 and tele["realloc_move"]["submitted_bytes"] > 0, f"{where}: {r['label']} must activate on vecgrow")
            else:
                require(tele["realloc_move"]["attempts"] == 0, f"{where}: {r['label']} realloc_move attempts outside vecgrow")
    else:
        require("fresh_advice_telemetry" not in r, f"{where}: unexpected telemetry")


def load_slot(slot):
    runs = []
    for i, run in enumerate(slot["runs"]):
        root = BASE / slot["dir"] / run
        machine_lines = (root / "machine.txt").read_text(encoding="utf-8").splitlines()
        require(f"git HEAD: {slot['head']}" in machine_lines, f"{slot['name']}/{run}: source HEAD mismatch")
        require(f"cpu: {slot['hosts'][i]} (4 logical cores)" in machine_lines, f"{slot['name']}/{run}: host/core mismatch")
        require("THP enabled: always [madvise] never" in machine_lines, f"{slot['name']}/{run}: THP mismatch")
        binary_line = read_scalar(root / "bin.sha256").split()
        require(binary_line and HEX.fullmatch(binary_line[0]) is not None, f"{slot['name']}/{run}: malformed binary SHA-256")
        raw_path = root / "data/raw.jsonl.gz"
        require(raw_path.is_file(), f"{slot['name']}/{run}: missing raw gzip")
        with gzip.open(raw_path, "rb") as f:
            raw = f.read()
        rawsha = hashlib.sha256(raw).hexdigest()
        rawsha_expected = read_scalar(root / "raw.sha256")
        require(HEX.fullmatch(rawsha_expected) is not None, f"{slot['name']}/{run}: malformed raw SHA-256")
        rawbytes_text = read_scalar(root / "raw.bytes")
        require(re.fullmatch(r"[0-9]+", rawbytes_text) is not None, f"{slot['name']}/{run}: malformed raw byte count")
        require(rawsha == rawsha_expected and len(raw) == int(rawbytes_text), f"{slot['name']}/{run}: decompressed raw digest/length mismatch")
        records = []
        for n, line in enumerate(raw.splitlines(), 1):
            if line.startswith(b"{"):
                try:
                    r = json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    raise ValueError(f"{slot['name']}/{run}:{n}: invalid JSON") from e
                require(isinstance(r, dict), f"{slot['name']}/{run}:{n}: JSON record is not an object")
                validate_record(slot, r, f"{slot['name']}/{run}:{n}")
                records.append(r)
            else:
                require(re.fullmatch(rb"RESULT [A-Za-z0-9_]+=[^\r\n]+", line) is not None, f"{slot['name']}/{run}:{n}: invalid diagnostic line")
        require(len(records) == EXPECTED_RECORDS_PER_RUN, f"{slot['name']}/{run}: expected {EXPECTED_RECORDS_PER_RUN} JSON records")
        expected_matrix = {(rep, scenario, label) for rep in range(1, REPS + 1) for scenario in SCENARIOS for label in slot["labels"]}
        seen = [(r["rep"], r["scenario"], r["label"]) for r in records]
        require(len(set(seen)) == EXPECTED_RECORDS_PER_RUN and set(seen) == expected_matrix, f"{slot['name']}/{run}: record matrix invalid/duplicate")
        by_group = {}
        for r in records:
            by_group.setdefault((r["rep"], r["scenario"]), []).append(r)
        for (rep, scenario), group in by_group.items():
            si = SCENARIOS.index(scenario)
            for k, r in enumerate(group):
                require(r["label"] == slot["labels"][(rep + si + k) % 6], f"{slot['name']}/{run}: positional rotation invalid at rep={rep}/{scenario}/k={k}")
            checks = {r["checksum"] for r in group}
            require(len(checks) == 1, f"{slot['name']}/{run}: checksum disagreement rep={rep}/{scenario}")
        runs.append({"run": run, "id": slot["run_ids"][i], "host": slot["hosts"][i], "head": slot["head"], "binary": binary_line[0], "rawsha": rawsha, "rawbytes": int(rawbytes_text), "rawgzbytes": raw_path.stat().st_size, "records": records})
    return runs


def load():
    return [(slot, load_slot(slot)) for slot in SLOTS]


def paired(values):
    logs = [math.log(x) for x in values]
    mean = statistics.mean(logs)
    half = T * statistics.stdev(logs) / math.sqrt(len(logs))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def classify(ci):
    _, lo, hi = ci
    return "below" if hi < 1 else "above" if lo > 1 else "contains"


def median_text(value, measure):
    if measure in ("peak_rss", "anon_huge_peak") and float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


def geo(ci):
    return ci[0]


def compute(slot, runs):
    ratios = {}
    for d in runs:
        lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
        for scenario in SCENARIOS:
            for num, den in slot["time_pairs"]:
                ratios[(d["run"], scenario, num, den)] = paired([lookup[(rep, scenario, num)]["ns_per_op"] / lookup[(rep, scenario, den)]["ns_per_op"] for rep in range(1, REPS + 1)])
            for num, den in slot["rss_pairs"]:
                ratios[(d["run"], scenario, num, den, "rss")] = paired([lookup[(rep, scenario, num)]["peak_rss"] / lookup[(rep, scenario, den)]["peak_rss"] for rep in range(1, REPS + 1)])
    medians = {}
    for d in runs:
        lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
        for scenario in MEDIAN_SCENARIOS:
            for label in slot["labels"]:
                medians[(d["run"], scenario, label)] = {m: statistics.median(lookup[(rep, scenario, label)][m] for rep in range(1, REPS + 1)) for m in ("ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms")}
                for m, v in medians[(d["run"], scenario, label)].items():
                    vals = [lookup[(rep, scenario, label)][m] for rep in range(1, REPS + 1)]
                    require(len(vals) == 12 and min(vals) <= v <= max(vals), f"{slot['name']}/{d['run']}: median integrity {scenario}/{label}/{m}")
    # RSS owner rule (per-cell): median(num peak_rss) / median(den peak_rss),
    # delta = median(num peak_rss) - median(den peak_rss); not per-rep ratios/diffs.
    rss_med = {}
    rss_delta = {}
    for d in runs:
        lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
        for scenario in SCENARIOS:
            for num, den in slot["rss_pairs"]:
                num_med = statistics.median(lookup[(rep, scenario, num)]["peak_rss"] for rep in range(1, REPS + 1))
                den_med = statistics.median(lookup[(rep, scenario, den)]["peak_rss"] for rep in range(1, REPS + 1))
                rss_med[(d["run"], scenario, num, den)] = num_med / den_med
                rss_delta[(d["run"], scenario, num, den)] = num_med - den_med
    return {"ratios": ratios, "medians": medians, "rss_med": rss_med, "rss_delta": rss_delta}


def activation_table(slot, runs):
    rows = []
    for label in slot["telem_labels"]:
        recs = [r for d in runs for r in d["records"] if r["label"] == label]
        active = [r for r in recs if r["fresh_advice_telemetry"]["realloc_move"]["attempts"] > 0]
        scen = sorted({r["scenario"] for r in active})
        med_attempts = statistics.median(r["fresh_advice_telemetry"]["realloc_move"]["attempts"] for r in active) if active else 0
        med_bytes = statistics.median(r["fresh_advice_telemetry"]["realloc_move"]["submitted_bytes"] for r in active) if active else 0
        rows.append({
            "label": label,
            "records": len(recs),
            "alloc_attempts": sum(r["fresh_advice_telemetry"]["alloc"]["attempts"] for r in recs),
            "alloc_bytes": sum(r["fresh_advice_telemetry"]["alloc"]["submitted_bytes"] for r in recs),
            "rm_attempts": sum(r["fresh_advice_telemetry"]["realloc_move"]["attempts"] for r in recs),
            "rm_bytes": sum(r["fresh_advice_telemetry"]["realloc_move"]["submitted_bytes"] for r in recs),
            "alloc_med_attempts": statistics.median(r["fresh_advice_telemetry"]["alloc"]["attempts"] for r in recs),
        "alloc_med_bytes": statistics.median(r["fresh_advice_telemetry"]["alloc"]["submitted_bytes"] for r in recs),
        "active_records": len(active),
            "active_scenarios": "/".join(scen),
            "med_attempts": med_attempts,
            "med_bytes": med_bytes,
        })
    return rows


def check_verdicts(slot, runs, computed, act):
    ratios = computed["ratios"]
    def geos(pair, scenario):
        return [geo(ratios[(d["run"], scenario, *pair)]) for d in runs]
    def paired_geo(num, den, scenario):
        vals = []
        for d in runs:
            lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
            vals.append(paired([lookup[(rep, scenario, num)]["ns_per_op"] / lookup[(rep, scenario, den)]["ns_per_op"] for rep in range(1, REPS + 1)]))
        return vals

    def assert_range(vals, lo, hi, what):
        verdict(all(lo <= v <= hi for v in vals), f"{what} outside [{lo}, {hi}]: {vals}")
    # RSS owner rule per cell (run×scenario×arm): pass iff median ratio <= 1.10 OR
    # median delta <= 64 MiB (negative deltas satisfy the delta arm); assert both
    # alternatives, never ratio alone.
    expected_fail = GUARD_FAIL_CELLS if slot["name"] == "thp" else set()
    observed_fail = set()
    for d in runs:
        for scenario in SCENARIOS:
            for num, den in slot["rss_pairs"]:
                rm_ = computed["rss_med"][(d["run"], scenario, num, den)]
                dl_ = computed["rss_delta"][(d["run"], scenario, num, den)]
                both_exceeded = rm_ > GUARD_RATIO and dl_ > GUARD_DELTA_BYTES
                if both_exceeded:
                    observed_fail.add((scenario, num))
                if (scenario, num) in expected_fail:
                    verdict(both_exceeded, f"guard must fail on BOTH conditions for {num}/{scenario} in {d['run']} (median ratio {rm_:.4f}, median delta {dl_ / MIB:.2f} MiB)")
                else:
                    verdict(not both_exceeded, f"unexpected guard failure for {num}/{scenario} in {d['run']} (median ratio {rm_:.4f}, median delta {dl_ / MIB:.2f} MiB)")
                if (scenario, num) == ("wild", "thp4"):
                    verdict(rm_ <= GUARD_RATIO and dl_ <= GUARD_DELTA_BYTES, f"wild thp4 must pass via both alternatives in {d['run']}")
    verdict(observed_fail == expected_fail, f"guard no-pass cells {sorted(observed_fail)} differ from expected {sorted(expected_fail)}")
    if slot["name"] == "ctl":
        # (a) sparse-touch `large` advantage for no advice on alloc-origin; noadv close to off.
        assert_range(geos(("noadv", "b"), "large"), 0.14, 0.40, "large noadv/b")
        assert_range(geos(("off", "b"), "large"), 0.30, 0.40, "large off/b")
        verdict(all(classify(ratios[(d["run"], "large", "noadv", "b")]) == "below" for d in runs), "large noadv/b not wholly below 1")
        verdict(all(classify(ratios[(d["run"], "large", "off", "b")]) == "below" for d in runs), "large off/b not wholly below 1")
        assert_range([geo(c) for c in paired_geo("noadv", "off", "large")], 0.90, 1.05, "large noadv/off")
        # (a) dense tradeoff: the same arms 1.6-2.3x slower, not a general win.
        assert_range(geos(("noadv", "b"), "large_dense"), 1.6, 2.35, "dense noadv/b")
        assert_range(geos(("off", "b"), "large_dense"), 2.2, 2.35, "dense off/b")
        assert_range(geos(("rm1", "b"), "large_dense"), 1.6, 2.3, "dense rm1/b")
        verdict(all(classify(ratios[(d["run"], "large_dense", "noadv", "b")]) == "above" for d in runs), "dense noadv/b not wholly above 1")
        verdict(all(classify(ratios[(d["run"], "large_dense", "off", "b")]) == "above" for d in runs), "dense off/b not wholly above 1")
        verdict(all(classify(ratios[(d["run"], "large_dense", "rm1", "b")]) == "above" for d in runs), "dense rm1/b not wholly above 1")
        assert_range([geo(c) for c in paired_geo("noadv", "off", "large_dense")], 0.98, 1.02, "dense noadv/off")
        # (b) realloc-move hint activates on vecgrow; the three ctl-slot point estimates stay
        # in [0.970, 1.005] but the minimum lower CI bound reaches ~0.945, so the interval
        # leaves room for a larger effect than the point estimates show.
        rm_ci = paired_geo("rm1", "b", "vecgrow")
        assert_range([g for g, _, _ in rm_ci], *RM1_VECGROW_POINT_RANGE, "vecgrow rm1/b point estimates")
        assert_range([min(lo for _, lo, _ in rm_ci)], *RM1_VECGROW_MIN_LO_CI_RANGE, "vecgrow rm1/b minimum lower CI bound")
        # (b) off/b vecgrow: Off also removes the vecgrow advice benefit — large slowdown.
        off_ci = paired_geo("off", "b", "vecgrow")
        assert_range([g for g, _, _ in off_ci], *OFF_VECGROW_RANGE, "vecgrow off/b")
        verdict(all(classify(ratios[(d["run"], "vecgrow", "off", "b")]) == "above" for d in runs), "vecgrow off/b not wholly above 1")
        verdict(all(classify(ratios[(d["run"], "vecgrow", "b", "mi")]) == "below" for d in runs), "vecgrow b/mi not wholly below 1")
        verdict(all(classify(ratios[(d["run"], "vecgrow", "noadv", "b")]) == "contains" for d in runs), "vecgrow noadv/b not containing 1 in every ctl run")
        for row in act:
            if row["label"] == "off":
                verdict(row["rm_attempts"] == 0 and row["rm_bytes"] == 0 and row["alloc_attempts"] == 0 and row["alloc_bytes"] == 0 and row["active_records"] == 0, f"{row['label']} must have zero activation on both origins")
            else:
                verdict(row["active_scenarios"] == "vecgrow", f"{row['label']} activation outside vecgrow")
                verdict(row["alloc_attempts"] == 0 and row["alloc_bytes"] == 0 and row["active_records"] == 36 and row["records"] == 324, f"{row['label']} activation counts mismatch")
        # (c) dense Large weakness: sefer 1.8-3.1x slower than mimalloc on every host.
        assert_range(geos(("b", "mi"), "large_dense"), 1.8, 3.1, "dense b/mi")
        verdict(all(classify(ratios[(d["run"], "large_dense", "b", "mi")]) == "above" for d in runs), "dense b/mi not wholly above 1")
    else:
        # (c) threshold 2/4 MiB: dense gain bounded 5-11%, large cost above 1, RSS costs.
        assert_range(geos(("thp2", "b"), "large_dense"), 0.88, 0.93, "dense thp2/b")
        assert_range(geos(("thp4", "b"), "large_dense"), 0.92, 0.95, "dense thp4/b")
        verdict(all(classify(ratios[(d["run"], "large_dense", "thp2", "b")]) == "below" for d in runs), "dense thp2/b not wholly below 1")
        verdict(all(classify(ratios[(d["run"], "large_dense", "thp4", "b")]) == "below" for d in runs), "dense thp4/b not wholly below 1")
        assert_range(geos(("thp2", "b"), "large"), 1.16, 1.23, "large thp2/b")
        assert_range(geos(("thp4", "b"), "large"), 1.11, 1.16, "large thp4/b")
        for d in runs:
            rss_large_t2 = geo(ratios[(d["run"], "large", "thp2", "b", "rss")])
            rss_large_t4 = geo(ratios[(d["run"], "large", "thp4", "b", "rss")])
            rss_wild_t2 = geo(ratios[(d["run"], "wild", "thp2", "b", "rss")])
            verdict(1.28 <= rss_large_t2 <= 1.30, f"large thp2 RSS outside +29%: {rss_large_t2}")
            verdict(1.18 <= rss_large_t4 <= 1.20, f"large thp4 RSS outside +19%: {rss_large_t4}")
            verdict(1.53 <= rss_wild_t2 <= 1.55, f"wild thp2 RSS outside +54%: {rss_wild_t2}")
            verdict(0.999 <= geo(ratios[(d["run"], "wild", "thp4", "b", "rss")]) <= 1.001, "wild thp4 RSS not neutral")
        verdict(all(classify(ratios[(d["run"], "large_dense", "b", "mi")]) == "above" for d in runs), "dense b/mi (thp slot) not wholly above 1")
        # (b) b/mi vecgrow below 1 per thp run.
        verdict(all(classify(ratios[(d["run"], "vecgrow", "b", "mi")]) == "below" for d in runs), "vecgrow b/mi (thp slot) not wholly below 1")
        verdict(all(classify(ratios[(d["run"], "vecgrow", "noadv", "b")]) == "contains" for d in runs), "vecgrow noadv/b not containing 1 in every thp run")
        for row in act:
            if row["label"] == "off":
                verdict(row["rm_attempts"] == 0 and row["rm_bytes"] == 0 and row["alloc_attempts"] == 0 and row["alloc_bytes"] == 0 and row["active_records"] == 0, f"{row['label']} must have zero activation on both origins")
            else:
                verdict(row["label"] == "noadv" and row["alloc_attempts"] == 0 and row["alloc_bytes"] == 0 and row["active_scenarios"] == "vecgrow" and row["active_records"] == 36 and row["records"] == 324, "thp slot noadv activation mismatch")
        assert_range(geos(("b", "mi"), "large_dense"), 1.7, 3.1, "dense b/mi (thp slot)")
        # (a) thp-slot cross-host noadv sparse/dense tradeoff mirrors the ctl slot.
        assert_range(geos(("noadv", "b"), "large"), 0.14, 0.40, "large noadv/b (thp slot)")
        verdict(all(classify(ratios[(d["run"], "large", "noadv", "b")]) == "below" for d in runs), "large noadv/b (thp slot) not wholly below 1")
        assert_range(geos(("noadv", "b"), "large_dense"), *THP_DENSE_NOADV_RANGE, "dense noadv/b (thp slot)")
        verdict(all(classify(ratios[(d["run"], "large_dense", "noadv", "b")]) == "above" for d in runs), "dense noadv/b (thp slot) not wholly above 1")


def render():
    slot_data = load()
    reps_per_slot = {slot["name"]: len({r["rep"] for d in runs for r in d["records"]}) for slot, runs in slot_data}
    require(len(set(reps_per_slot.values())) == 1, f"repetition counts differ across slots: {reps_per_slot}")
    n_reps_g = next(iter(reps_per_slot.values()))
    n_lab_g = len(SLOTS[0]["labels"])
    require(all(len(s["labels"]) == n_lab_g for s in SLOTS), "label counts differ across slots")
    require(EXPECTED_RECORDS_PER_RUN == n_lab_g * len(SCENARIOS) * n_reps_g, "expected per-run record count does not equal labels × scenarios × repetitions")
    require(n_reps_g == 2 * n_lab_g, f"{n_reps_g} repetitions is not two full cycles of {n_lab_g} labels")
    md = ["# P353 cross-slot board", "", f"All ratios name numerator / denominator. Time ratios are paired geometric means and two-sided 95% Student-t confidence intervals from {n_reps_g} paired repetition log ratios (t=2.201); `<1` means the numerator is faster/smaller. RSS ratios use paired peak RSS bytes. `ns_per_op` is ns/op; `peak_rss` and `anon_huge_peak` are bytes; `faults` are counts; `kernel_ms` is milliseconds. No across-host pooled estimate is made: every row belongs to one run on one host.", "", f"The positional label rotation is `labels[(rep + scenario_index + k) % {n_lab_g}]`, rep=1..{n_reps_g} and k=0..{n_lab_g - 1}; {n_reps_g} is two full cycles of {n_lab_g} labels, so every label takes every position exactly twice per scenario.", ""]
    ratios_all = {}
    medians_all = {}
    computed_all = {}
    acts = {}
    run_names_all = {}
    slot_count_parts = []
    total_records = 0
    for slot, runs in slot_data:
        computed = compute(slot, runs)
        acts[slot["name"]] = activation_table(slot, runs)
        check_verdicts(slot, runs, computed, acts[slot["name"]])
        n_reps = len({r["rep"] for d in runs for r in d["records"]})
        per_run = len(runs[0]["records"])
        verdict(all(len(d["records"]) == per_run for d in runs), f"{slot['name']}: per-run record counts differ across runs")
        verdict(per_run == len(slot["labels"]) * len(SCENARIOS) * n_reps, f"{slot['name']}: per-run record count does not equal labels × scenarios × repetitions")
        run_names_all[slot["name"]] = [d["run"] for d in runs]
        slot_total = sum(len(d["records"]) for d in runs)
        verdict(slot_total == len(runs) * per_run, f"{slot['name']}: slot total does not equal runs × records per run")
        slot_count_parts.append(f"slot `{slot['name']}` {len(slot['labels'])} labels × {len(SCENARIOS)} scenarios × {n_reps} repetitions = {per_run} records per run; {len(runs)} runs × {per_run} records per run = {slot_total} slot total")
        total_records += slot_total
        ratios, medians = computed["ratios"], computed["medians"]
        ratios_all[slot["name"]] = ratios
        medians_all[slot["name"]] = medians
        computed_all[slot["name"]] = computed
        md += [f"## Slot `{slot['name']}` run provenance", "", "| Run | Host | Measured HEAD | Run ID (fixed expected CI identity) | Binary SHA-256 | Decompressed raw SHA-256 | Decompressed raw bytes | Compressed gzip bytes |", "|---|---|---|---:|---|---|---:|---:|"]
        for d in runs:
            md.append(f"| {d['run']} | {d['host']} (4 logical cores; Linux THP `always [madvise] never`) | `{d['head']}` | {d['id']} | `{d['binary']}` | `{d['rawsha']}` | {d['rawbytes']} | {d['rawgzbytes']} |")
        md += ["", f"### Slot `{slot['name']}` paired timing ratios", "", "Each entry: geometric mean [95% CI]; numerator and denominator appear in the column heading.", ""]
        for s in SCENARIOS:
            head = " | ".join("/".join(p) for p in slot["time_pairs"])
            md += [f"#### {s}", "", f"| Run | {head} |", "|---|" + "---:|" * len(slot["time_pairs"])]
            for d in runs:
                vals = [ratios[(d["run"], s, *p)] for p in slot["time_pairs"]]
                md.append("| " + d["run"] + " | " + " | ".join(f"{g:.4f} [{lo:.4f}; {hi:.4f}]" for g, lo, hi in vals) + " |")
            md.append("")
        md += [f"### Slot `{slot['name']}` paired peak-RSS ratios", "", ""]
        head = " | ".join("/".join(p) for p in slot["rss_pairs"])
        for s in SCENARIOS:
            md += [f"#### {s}", "", f"| Run | {head} |", "|---|" + "---:|" * len(slot["rss_pairs"])]
            for d in runs:
                vals = [ratios[(d["run"], s, *p, "rss")] for p in slot["rss_pairs"]]
                md.append("| " + d["run"] + " | " + " | ".join(f"{g:.4f} [{lo:.4f}; {hi:.4f}]" for g, lo, hi in vals) + " |")
            md.append("")
        md += [f"### Slot `{slot['name']}` per-label medians for `large`, `large_dense`, `vecgrow`", "", f"Median over {n_reps} repetitions per run and label; RSS and anon huge are bytes.", ""]
        for s in MEDIAN_SCENARIOS:
            md += [f"#### {s}", "", "| Run | Label | ns_per_op (ns/op) | peak_rss (bytes) | anon_huge_peak (bytes) | faults (count) | kernel_ms (ms) |", "|---|---|---:|---:|---:|---:|---:|"]
            for d in runs:
                for a in slot["labels"]:
                    v = medians[(d["run"], s, a)]
                    md.append(f"| {d['run']} | {a} | {v['ns_per_op']:g} | {median_text(v['peak_rss'], 'peak_rss')} | {median_text(v['anon_huge_peak'], 'anon_huge_peak')} | {v['faults']:g} | {v['kernel_ms']:g} |")
            md.append("")
        act = activation_table(slot, runs)
        md += [f"### Slot `{slot['name']}` fresh-advice activation totals", "", "Telemetry counts advice-wrapper attempts and submitted bytes, not realloc operations or moves. Realloc_move medians are over the N activated records named in the row (exact `N of M`, M = all telemetry records in the row); alloc medians are over all M records.", "", "| Telem arm | Records (N of M with realloc_move attempts > 0) | Active scenario | alloc attempts | alloc submitted bytes | realloc_move attempts | realloc_move submitted bytes | alloc median attempts/record (over all M) | alloc median bytes/record (over all M) | realloc_move median attempts/active record (N of M) | realloc_move median bytes/active record (N of M) |", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for row in act:
            md.append(f"| {row['label']} | {row['active_records']} of {row['records']} | {row['active_scenarios']} | {row['alloc_attempts']} | {row['alloc_bytes']} | {row['rm_attempts']} | {row['rm_bytes']} | {row['alloc_med_attempts']:g} | {median_text(row['alloc_med_bytes'], 'peak_rss')} | {row['med_attempts']:g} | {median_text(row['med_bytes'], 'peak_rss')} |")
        md.append("")

    # Headline block: the generated numerical assertions the narrative cites.
    ctlr, thpr = ratios_all["ctl"], ratios_all["thp"]

    def act_row(slot_name, label):
        return next(r for r in acts[slot_name] if r["label"] == label)

    def act_sentence(slot_name, labels):
        parts = []
        for label in labels:
            r = act_row(slot_name, label)
            if r["active_records"] > 0:
                parts.append(f"{label} {r['active_records']} of {r['records']} (all `{r['active_scenarios']}`, median {r['med_attempts']:g} attempts and {median_text(r['med_bytes'], 'peak_rss')} submitted bytes per active record)")
            else:
                parts.append(f"{label} {r['active_records']} of {r['records']} with both origins at zero attempts and zero bytes in every record")
        alloc_meds = ", ".join(f"{r['label']} median {r['alloc_med_attempts']:g} attempts and {median_text(r['alloc_med_bytes'], 'peak_rss')} submitted bytes over all {r['records']} records" for r in acts[slot_name])
        return f"slot `{slot_name}` — active records (realloc_move attempts > 0) as active of total: " + "; ".join(parts) + f"; alloc medians: {alloc_meds}."

    n_runs_g = len(next(iter(run_names_all.values())))
    require(all(len(v) == n_runs_g for v in run_names_all.values()), "run counts differ across slots")
    total_runs = sum(len(v) for v in run_names_all.values())
    lines = ["### Generated measurement headline", "", f"Counts are over the committed raw records of both slots ({'; '.join(slot_count_parts)}; {total_records} records total). Every interval is a paired 95% Student-t interval from {n_reps_g} log ratios of one run; no across-host pooling."]
    for slot_name, ratios, pairs in (("ctl", ctlr, SLOTS[0]["time_pairs"]), ("thp", thpr, SLOTS[1]["time_pairs"])):
        run_names = run_names_all[slot_name]
        n_cells = len(run_names) * len(SCENARIOS)
        counts = {}
        for pair in pairs:
            c = {"above": 0, "contains": 0, "below": 0}
            for run in run_names:
                for s in SCENARIOS:
                    c[classify(ratios[(run, s, *pair)])] += 1
            counts[pair] = c
        lines.append("")
        lines.append(f"Slot `{slot_name}` paired timing-ratio interval classifications over all {n_cells} run×scenario cells:")
        for pair, c in counts.items():
            lines.append(f"- {'/'.join(pair)}: {c['above']} of {n_cells} above 1; {c['contains']} of {n_cells} contains 1; {c['below']} of {n_cells} below 1.")
    lines += [
        "",
        f"`large` and `large_dense` paired timing ratios, geometric mean over the {n_reps_g} pairs per run (numerator / denominator; {total_runs} runs, {len(SLOT_NAMES)} slots):",
        "",
        "| Slot | Run | noadv/b (`large`) | off/b (`large`) | rm1/b (`large`) | thp2/b (`large`) | thp4/b (`large`) | noadv/b (`large_dense`) | off/b (`large_dense`) | rm1/b (`large_dense`) | thp2/b (`large_dense`) | thp4/b (`large_dense`) | b/mi (`large_dense`) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for slot_name in SLOT_NAMES:
        for run in run_names_all[slot_name]:
            cells = []
            for scenario in ("large", "large_dense"):
                for pair in (("noadv", "b"), ("off", "b"), ("rm1", "b"), ("thp2", "b"), ("thp4", "b")):
                    ratios = ctlr if slot_name == "ctl" else thpr
                    if pair[0] in SLOTS[0 if slot_name == "ctl" else 1]["labels"]:
                        cells.append(f"{geo(ratios[(run, scenario, *pair)]):.4f}")
                    else:
                        cells.append("—")
            ratios = ctlr if slot_name == "ctl" else thpr
            cells.append(f"{geo(ratios[(run, 'large_dense', 'b', 'mi')]):.4f}")
            lines.append(f"| {slot_name} | {run} | " + " | ".join(cells) + " |")
    # Everything below is computed from the loaded records: no measured value is hard-coded.
    slot_labels = {s["name"]: s["labels"] for s in SLOTS}

    def medv(slot_name, run, scenario, label, measure):
        return medians_all[slot_name][(run, scenario, label)][measure]

    def cross_med(scenario, labels, measure):
        return [medv(s, r, scenario, l, measure) for s in SLOT_NAMES for r in RUN_NAMES for l in labels if l in slot_labels[s]]

    def span(vals, fmt):
        return f"{fmt(min(vals))}-{fmt(max(vals))}"

    def ci_list(cis):
        return ", ".join(f"{g:.4f} [{lo:.4f}; {hi:.4f}]" for g, lo, hi in cis)

    def share_pct(scenario, label):
        return [100.0 * medv(s, r, scenario, label, "anon_huge_peak") / medv(s, r, scenario, label, "peak_rss") for s in SLOT_NAMES for r in RUN_NAMES if label in slot_labels[s]]

    rm_ci = [ctlr[(r, "vecgrow", "rm1", "b")] for r in run_names_all["ctl"]]
    off_ci = [ctlr[(r, "vecgrow", "off", "b")] for r in run_names_all["ctl"]]
    dense_neutral = [geo(ctlr[(r, "large_dense", a, "b", "rss")]) for r in RUN_NAMES for a in ("noadv", "off", "rm1")]
    large_shrink = [geo(ctlr[(r, "large", a, "b", "rss")]) for r in run_names_all["ctl"] for a in ("noadv", "off", "rm1")]
    # Ratio of median peak RSS (the owner-guard quantity), kept separate from the paired
    # per-repetition geometric mean above; never conflated in the generated text.
    large_shrink_medratio = [computed_all["ctl"]["rss_med"][(r, "large", a, "b")] for r in run_names_all["ctl"] for a in ("noadv", "off", "rm1")]
    dense_neutral_medratio = [computed_all["ctl"]["rss_med"][(r, "large_dense", a, "b")] for r in run_names_all["ctl"] for a in ("noadv", "off", "rm1")]
    b_share = share_pct("large_dense", "b")
    mi_share = share_pct("large_dense", "mi")
    b_share_num = cross_med("large_dense", ("b",), "anon_huge_peak")
    b_share_den = cross_med("large_dense", ("b",), "peak_rss")
    mi_share_num = cross_med("large_dense", ("mi",), "anon_huge_peak")
    mi_share_den = cross_med("large_dense", ("mi",), "peak_rss")
    t2_anon = [medv("thp", r, "large_dense", "thp2", "anon_huge_peak") for r in RUN_NAMES]
    t4_anon = [medv("thp", r, "large_dense", "thp4", "anon_huge_peak") for r in RUN_NAMES]
    noadv_kmin = min(cross_med("large_dense", ("noadv",), "kernel_ms"))
    verdict(noadv_kmin == NOADV_DENSE_KERNEL_MS_MIN, f"noadv large_dense minimum kernel_ms median expected {NOADV_DENSE_KERNEL_MS_MIN}, got {noadv_kmin}")
    for run in RUN_NAMES:
        for label in ("noadv", "off", "rm1"):
            shrink = medv("ctl", run, "large", label, "peak_rss") / medv("ctl", run, "large", "b", "peak_rss")
            neutral = medv("ctl", run, "large_dense", label, "peak_rss") / medv("ctl", run, "large_dense", "b", "peak_rss")
            verdict(LARGE_RSS_SHRINK_RANGE[0] <= shrink <= LARGE_RSS_SHRINK_RANGE[1], f"large {label} peak_rss ratio to b outside {LARGE_RSS_SHRINK_RANGE}: {shrink:.4f}")
            verdict(DENSE_RSS_NEUTRAL_RANGE[0] <= neutral <= DENSE_RSS_NEUTRAL_RANGE[1], f"large_dense {label} peak_rss ratio to b outside {DENSE_RSS_NEUTRAL_RANGE}: {neutral:.4f}")
    telem_records = sum(row["records"] for slot_rows in acts.values() for row in slot_rows)
    telemetry_absent = total_records - telem_records
    verdict(telemetry_absent == EXPECTED_TELEMETRY_ABSENT, f"telemetry-absent record count expected {EXPECTED_TELEMETRY_ABSENT}, got {telemetry_absent}")
    wild_t4_ratio = statistics.median([computed_all["thp"]["rss_med"][(r, "wild", "thp4", "b")] for r in RUN_NAMES])
    wild_t4_delta = statistics.median([computed_all["thp"]["rss_delta"][(r, "wild", "thp4", "b")] for r in RUN_NAMES])
    lines += [
        "",
        f"`vecgrow` paired timing ratios (geometric mean [95% CI] over {n_reps_g} pairs per run): rm1/b " + ci_list(rm_ci) + " — point estimates " + span([g for g, _, _ in rm_ci], lambda v: f"{v:.4f}") + ", minimum lower CI bound " + f"{min(lo for _, lo, _ in rm_ci):.4f}" + ", so the largest point-estimate departure from 1 is " + f"{max(abs(g - 1) for g, _, _ in rm_ci) * 100:.1f}%" + " while the interval still admits a larger effect; off/b " + ci_list(off_ci) + " (both ctl slot; wholly above 1); noadv/b " + ci_list([ctlr[(r, "vecgrow", "noadv", "b")] for r in RUN_NAMES]) + " (ctl slot) and " + ci_list([thpr[(r, "vecgrow", "noadv", "b")] for r in RUN_NAMES]) + " (thp slot); b/mi " + ci_list([ctlr[(r, "vecgrow", "b", "mi")] for r in RUN_NAMES]) + " (ctl slot) and " + ci_list([thpr[(r, "vecgrow", "b", "mi")] for r in RUN_NAMES]) + " (thp slot), every interval wholly below 1.",
        "",
        f"Paired peak-RSS ratios (geometric mean over {n_reps_g} pairs): `large` thp2/b " + ", ".join(f"{geo(thpr[(r, 'large', 'thp2', 'b', 'rss')]):.4f}" for r in RUN_NAMES) + "; `large` thp4/b " + ", ".join(f"{geo(thpr[(r, 'large', 'thp4', 'b', 'rss')]):.4f}" for r in RUN_NAMES) + "; `wild` thp2/b " + ", ".join(f"{geo(thpr[(r, 'wild', 'thp2', 'b', 'rss')]):.4f}" for r in RUN_NAMES) + "; `wild` thp4/b " + ", ".join(f"{geo(thpr[(r, 'wild', 'thp4', 'b', 'rss')]):.4f}" for r in RUN_NAMES) + f". On `large_dense` the ctl-slot arms noadv/b, off/b, rm1/b have paired per-repetition peak-RSS ratios {span(dense_neutral, lambda v: f'{v:.4f}')} across runs and ratio of median peak RSS {span(dense_neutral_medratio, lambda v: f'{v:.4f}')}; on sparse `large` the same arms shrink peak RSS to {span(large_shrink, lambda v: f'{v:.4f}')} of `b` (paired geometric mean of per-repetition ratios; ratio of median peak RSS {span(large_shrink_medratio, lambda v: f'{v:.4f}')}).",
        "",
        f"`large_dense` medians across the {total_runs} runs: Sefer `b` anon_huge_peak {span(b_share_num, lambda v: str(int(v)))} bytes versus noadv/off/rm1 {span(cross_med('large_dense', ('noadv', 'off', 'rm1'), 'anon_huge_peak'), lambda v: str(int(v)))} bytes and thp2 {span(t2_anon, lambda v: str(int(v)))} / thp4 {span(t4_anon, lambda v: str(int(v)))} bytes; anon_huge_peak share of peak_rss on run×label medians: `b` {span(b_share, lambda v: f'{v:.2f}')}% (numerators {span(b_share_num, lambda v: str(int(v)))} over denominators {span(b_share_den, lambda v: str(int(v)))} bytes), `mi` {span(mi_share, lambda v: f'{v:.2f}')}% (numerators {span(mi_share_num, lambda v: str(int(v)))} over denominators {span(mi_share_den, lambda v: str(int(v)))} bytes); faults across run medians: b/ctl {span(cross_med('large_dense', ('b', 'ctl'), 'faults'), lambda v: f'{v:g}')}, noadv/off/rm1 {span(cross_med('large_dense', ('noadv', 'off', 'rm1'), 'faults'), lambda v: f'{v:g}')}, thp2 {span([medv('thp', r, 'large_dense', 'thp2', 'faults') for r in RUN_NAMES], lambda v: f'{v:g}')}, thp4 {span([medv('thp', r, 'large_dense', 'thp4', 'faults') for r in RUN_NAMES], lambda v: f'{v:g}')}, mi {span(cross_med('large_dense', ('mi',), 'faults'), lambda v: f'{v:g}')}; kernel_ms medians: b/ctl {span(cross_med('large_dense', ('b', 'ctl'), 'kernel_ms'), lambda v: f'{v:g}')}, noadv/off/rm1 {span(cross_med('large_dense', ('noadv', 'off', 'rm1'), 'kernel_ms'), lambda v: f'{v:g}')} (noadv minimum {noadv_kmin:g}), thp2 {span([medv('thp', r, 'large_dense', 'thp2', 'kernel_ms') for r in RUN_NAMES], lambda v: f'{v:g}')}, thp4 {span([medv('thp', r, 'large_dense', 'thp4', 'kernel_ms') for r in RUN_NAMES], lambda v: f'{v:g}')}, mi {span(cross_med('large_dense', ('mi',), 'kernel_ms'), lambda v: f'{v:g}')}.",
        "",
        f"`large` medians: Sefer `b` peak_rss {span(cross_med('large', ('b',), 'peak_rss'), lambda v: f'{v / MIB:.1f}')} MiB with anon_huge_peak {span(cross_med('large', ('b',), 'anon_huge_peak'), lambda v: f'{v / MIB:.1f}')} MiB, kernel_ms {span(cross_med('large', ('b',), 'kernel_ms'), lambda v: f'{v:g}')}; noadv/off/rm1 peak_rss {span(cross_med('large', ('noadv', 'off', 'rm1'), 'peak_rss'), lambda v: f'{v / MIB:.1f}')} MiB (paired geometric mean of per-repetition peak-RSS ratios to `b` {span(large_shrink, lambda v: f'{v:.4f}')}; ratio of median peak RSS to `b` {span(large_shrink_medratio, lambda v: f'{v:.4f}')}) with anon_huge_peak {span(cross_med('large', ('noadv', 'off', 'rm1'), 'anon_huge_peak'), lambda v: f'{v / MIB:.1f}')} MiB, kernel_ms {span(cross_med('large', ('noadv', 'off', 'rm1'), 'kernel_ms'), lambda v: f'{v:g}')}; thp2 peak_rss {span([medv('thp', r, 'large', 'thp2', 'peak_rss') for r in RUN_NAMES], lambda v: f'{v / MIB:.1f}')} MiB, thp4 {span([medv('thp', r, 'large', 'thp4', 'peak_rss') for r in RUN_NAMES], lambda v: f'{v / MIB:.1f}')} MiB; mi peak_rss {span(cross_med('large', ('mi',), 'peak_rss'), lambda v: f'{v / MIB:.1f}')} MiB with anon_huge_peak {span(cross_med('large', ('mi',), 'anon_huge_peak'), lambda v: f'{v / MIB:.1f}')} MiB and kernel_ms {span(cross_med('large', ('mi',), 'kernel_ms'), lambda v: f'{v:g}')}.",
    ]
    # Directional verdicts: every statement below is backed by check_verdicts assertions;
    # the narrative outside the block cites these lines and repeats no measured value.
    def geo_span(slot_name, scenario, pair):
        return span([geo((ctlr if slot_name == "ctl" else thpr)[(r, scenario, *pair)]) for r in run_names_all[slot_name]], lambda v: f"{v:.4f}")

    rm_point_span = span([g for g, _, _ in rm_ci], lambda v: f"{v:.4f}")
    rm_max_dev = max(abs(g - 1) for g, _, _ in rm_ci)
    rm_min_lo = min(lo for _, lo, _ in rm_ci)
    lines += [
        "",
        "Directional verdicts (each statement is backed by a checker assertion; the report narrative cites these lines and carries no measured value of its own):",
        f"- `noadv` and `off` are both no-advice-on-alloc arms and trade sparse `large` against dense `large_dense`: on `large` their paired timing intervals are wholly below 1 on every run (paired geometric means noadv/b {geo_span('ctl', 'large', ('noadv', 'b'))} and {geo_span('thp', 'large', ('noadv', 'b'))}, off/b {geo_span('ctl', 'large', ('off', 'b'))}); on `large_dense` the same pairs are wholly above 1 on every run (noadv/b {geo_span('ctl', 'large_dense', ('noadv', 'b'))} and {geo_span('thp', 'large_dense', ('noadv', 'b'))}, off/b {geo_span('ctl', 'large_dense', ('off', 'b'))}) — a tradeoff, not a general win.",
        f"- Off and `noadv` diverge on `vecgrow`: off/b is wholly above 1 in every ctl-slot run (paired geometric means {ci_list(off_ci)}), while noadv/b intervals contain 1 in every run of both slots.",
        f"- `rm1` on `vecgrow`: point estimates {rm_point_span}; the largest observed point-estimate departure from 1 is about {rm_max_dev * 100:.0f}% and the minimum lower CI bound is {rm_min_lo:.4f}, so the intervals admit a larger effect than the point estimates show.",
        "- Lowering the block threshold from 8 MiB to 2/4 MiB helps dense `large_dense` time (thp2/b and thp4/b wholly below 1 on every thp run) but costs peak RSS on sparse `large` and on `wild` thp2 (guard table above); the per-cell RSS owner rule rejects both threshold candidates on `large` in every run and thp2 on `wild`, while `wild` thp4 passes via both alternatives.",
        f"- On `large_dense` the ctl-slot arms are RSS-neutral: paired per-repetition ratios {span(dense_neutral, lambda v: f'{v:.4f}')}, ratio of median peak RSS {span(dense_neutral_medratio, lambda v: f'{v:.4f}')}.",
    ]
    lines += ["", f"Per-cell RSS owner rule (pass iff median peak-RSS ratio <= 1.10 OR median delta <= 64 MiB, per run×scenario×arm on the {n_reps_g}-rep median peak RSS of the cell; negative deltas satisfy the delta arm):", "", f"| Slot | Pair | Scenario | median ratio (min-max over runs) | median delta (min-max, MiB) | runs failing both conditions (of {n_runs_g}) |", "|---|---|---|---:|---:|---:|"]
    for slot_name in SLOT_NAMES:
        for scenario in SCENARIOS:
            for num, den in SLOTS[SLOT_NAMES.index(slot_name)]["rss_pairs"]:
                rvals = [computed_all[slot_name]["rss_med"][(r, scenario, num, den)] for r in RUN_NAMES]
                dvals = [computed_all[slot_name]["rss_delta"][(r, scenario, num, den)] for r in RUN_NAMES]
                fails = sum(1 for rv, dv in zip(rvals, dvals) if rv > GUARD_RATIO and dv > GUARD_DELTA_BYTES)
                lines.append(f"| {slot_name} | {num}/{den} | {scenario} | {span(rvals, lambda v: f'{v:.4f}')} | {span(dvals, lambda v: f'{v / MIB:.2f}')} | {fails} |")
    fail_all = [
        (slot_name, s, num)
        for slot_name in SLOT_NAMES
        for s in SCENARIOS
        for num, den in SLOTS[SLOT_NAMES.index(slot_name)]["rss_pairs"]
        if all(
            computed_all[slot_name]["rss_med"][(r, s, num, den)] > GUARD_RATIO
            and computed_all[slot_name]["rss_delta"][(r, s, num, den)] > GUARD_DELTA_BYTES
            for r in RUN_NAMES
        )
    ]
    fail_txt = "; ".join(f"`{num}` fails the rule on `{s}` in every run (ratio and delta both above the thresholds)" for _, s, num in fail_all)
    lines += ["", f"Guard outcome: {fail_txt}; `wild` thp4 passes via both alternatives (median ratio {wild_t4_ratio:.4f}, median delta {wild_t4_delta / MIB:.2f} MiB); every ctl-slot cell passes on at least one alternative.", ""]
    lines.append("Fresh-advice activation (telemetry counts advice-wrapper attempts and submitted bytes, not realloc operations or moves): " + act_sentence("ctl", ("noadv", "rm1", "off")) + " " + act_sentence("thp", ("noadv",)) + f" Telemetry is absent from every b/ctl/mi/thp2/thp4 record ({telemetry_absent} records; {total_records} total minus {telem_records} telemetry-label records).")
    lines += ["", f"Source integrity: {len(SLOT_NAMES) * len(RUN_NAMES)} of {len(SLOT_NAMES) * len(RUN_NAMES)} runs decompress to exactly the committed raw.sha256 digest and raw.bytes count; all {total_records} checksums agree within their (rep, scenario) group; every record matches its slot rotation position."]
    return "\n".join(md), "\n".join(lines), ratios_all, medians_all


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


# Human narrative (everything outside the marker block) must be measurement-only prose:
# factual setup, definitions and the owner rule are allowed; measured numbers, sizes,
# percentages and direction claims must live in the generated block.
NARRATIVE_DECIMAL_ALLOW = ("1.100.1", "2.201", "0.03125")
NARRATIVE_OWNER_RULE_ALLOW = ("+10%", "+64 MiB", "95%")
# Stale-direction phrases and generic direction wording that must never reappear in the
# manually maintained narrative; measured conclusions live only in the generated block.
NARRATIVE_FORBIDDEN_PHRASES = (
    "Raising the threshold",
    "Lowering the threshold",
    "wholly above",
    "wholly below",
    "faster than",
    "slower than",
    "at most",
    "about three percent",
    "at least one alternative",
    "tradeoff",
    "weakness",
    "confirmed",
)
REQUIRED_NARRATIVE_LITERALS = (
    "measurement only",
    "every measured number behind these statements lives in the generated block",
    "per-cell RSS owner rule",
    "generated block",
)
# Standalone result-direction wording must never appear in the manually maintained
# narrative; measured conclusions live only in the generated block. Lines carrying the
# hypothesis-only caveat (the <2 MiB eligibility statement) are stripped before this
# scan, so the caveat itself is not a violation.
NARRATIVE_FORBIDDEN_RESULT_WORDS = (
    "win", "wins", "loss", "losses", "regression", "regressions",
    "cost", "costs", "gain", "gains", "improve", "improves", "improved",
    "improvement", "improvements", "fails", "passes", "beat", "beats",
    "worse", "better",
)


def check_report_narrative(report_text):
    require(report_text.count(BOARD_BEGIN) == 1 and report_text.count(BOARD_END) == 1, "report markers must each occur exactly once")
    start = report_text.index(BOARD_BEGIN)
    end = report_text.index(BOARD_END)
    narrative = report_text[:start] + report_text[end + len(BOARD_END):]
    for lit in REQUIRED_NARRATIVE_LITERALS:
        require(lit in narrative, f"report narrative missing required literal: {lit!r}")
    for lit in NARRATIVE_FORBIDDEN_PHRASES:
        require(lit not in narrative, f"report narrative contains forbidden stale-direction phrase: {lit!r}")
    # Drop the hypothesis-only caveat lines, then reject any standalone result-direction
    # word (case-insensitive, word-bounded) in the remaining narrative.
    stripped = "\n".join(
        line for line in narrative.splitlines()
        if "hypothesis" not in line.lower()
    )
    word_pattern = r"\b(?:" + "|".join(NARRATIVE_FORBIDDEN_RESULT_WORDS) + r")\b"
    hits = sorted({m.group(0) for m in re.finditer(word_pattern, stripped, flags=re.IGNORECASE)})
    require(
        not hits,
        f"report narrative contains result-direction wording outside the generated block: {hits}",
    )
    cleaned = narrative
    for lit in NARRATIVE_DECIMAL_ALLOW + NARRATIVE_OWNER_RULE_ALLOW:
        cleaned = cleaned.replace(lit, "")
    for pattern, what in (
        (r"\d+\.\d+", "decimal number (measured-value claim)"),
        (r"\d+\s*(?:%|percent)", "percentage value"),
        (r"\b\d+\s+of\s+\d+\b", "count-of-total claim"),
        (r"\b\d+(?:\.\d+)?\s*[x×]\s*(?:faster|slower|smaller|larger)", "direction claim"),
        (r"\b(?:faster|slower|smaller|larger|higher|lower)\s+than\b", "comparative direction claim"),
        (r"\b\d+(?:\.\d+)?\s*(?:to|–|-)\s*\d+(?:\.\d+)?\s*(?:of|against)\b", "range-versus-base claim"),
    ):
        hits = sorted(set(re.findall(pattern, cleaned)))
        require(not hits, f"report narrative contains {what} outside the generated block: {hits}")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        outputs = {BASE / "p353_board.md": None, BASE / "p353_board.csv": None, REPORT: None}
        md, headline, ratios_all, medians_all = render()
        outputs[BASE / "p353_board.md"] = md
        out = io.StringIO(newline="")
        w = csv.writer(out, lineterminator="\n")
        w.writerow(("record_type", "slot", "run", "host", "head", "run_id", "binary_sha256", "raw_sha256", "raw_bytes", "raw_gzip_bytes", "scenario", "numerator", "denominator", "measure", "geometric_mean", "ci_low", "ci_high", "unit", "label", "median", "attempts", "submitted_bytes", "records"))
        for slot, runs in load():
            ratios, medians = ratios_all[slot["name"]], medians_all[slot["name"]]
            for d in runs:
                for s in SCENARIOS:
                    for num, den in slot["time_pairs"]:
                        g, lo, hi = ratios[(d["run"], s, num, den)]
                        w.writerow(("ratio", slot["name"], d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], s, num, den, "ns_per_op", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", "", ""))
                    for num, den in slot["rss_pairs"]:
                        g, lo, hi = ratios[(d["run"], s, num, den, "rss")]
                        w.writerow(("ratio", slot["name"], d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], s, num, den, "peak_rss", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", "", ""))
                for (run, sc, label), metrics in medians.items():
                    if run == d["run"] and sc in MEDIAN_SCENARIOS:
                        for measure, value in metrics.items():
                            unit = {"ns_per_op": "ns/op", "peak_rss": "bytes", "anon_huge_peak": "bytes", "faults": "count", "kernel_ms": "ms"}[measure]
                            w.writerow(("median", slot["name"], d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], sc, "", "", measure, "", "", "", unit, label, median_text(value, measure), "", "", ""))
            for row in activation_table(slot, runs):
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", row["active_scenarios"], "", "", "realloc_move", "", "", "", "attempts/bytes", row["label"], f"{row['med_attempts']:g}", row["rm_attempts"], row["rm_bytes"], f"{row['active_records']} of {row['records']}"))
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", row["active_scenarios"], "", "", "realloc_move_median", "", "", "", "attempts/bytes", row["label"], f"{row['med_attempts']:g}", "", "", f"{row['active_records']} of {row['records']}"))
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", row["active_scenarios"], "", "", "realloc_move_median_bytes", "", "", "", "bytes", row["label"], median_text(row["med_bytes"], "peak_rss"), "", "", f"{row['active_records']} of {row['records']}"))
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", "", "alloc", "", "alloc", "", "", "", "attempts/bytes", row["label"], "", row["alloc_attempts"], row["alloc_bytes"], row["records"]))
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", "", "alloc", "", "alloc_median", "", "", "", "attempts/bytes", row["label"], f"{row['alloc_med_attempts']:g}", "", "", row["records"]))
                w.writerow(("activation", slot["name"], "all", "", "", "", "", "", "", "", "", "alloc", "", "alloc_median_bytes", "", "", "", "bytes", row["label"], median_text(row["alloc_med_bytes"], "peak_rss"), "", "", row["records"]))
        outputs[BASE / "p353_board.csv"] = out.getvalue()
        with REPORT.open("r", encoding="utf-8", newline="") as f:
            report_text = f.read()
        check_report_narrative(report_text)
        if args.write:
            outputs[REPORT] = replace_headline_block(report_text, headline)
        else:
            check_headline_block(report_text, headline)
        if args.write:
            for path, text in outputs.items():
                path.write_text(text, encoding="utf-8", newline="")
            print("wrote p353_board.md, p353_board.csv, and report headline block")
        else:
            stale = [p.name for p, text in outputs.items() if p != REPORT and (not p.exists() or p.read_bytes() != text.encode("utf-8"))]
            if stale:
                raise ValueError("generated output differs: " + ", ".join(stale))
            print("p353_board.md, p353_board.csv, and report headline block are current")
    except Exception as exc:
        print(f"p353_board: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
