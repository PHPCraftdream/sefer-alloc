#!/usr/bin/env python3
"""Offline P410 evidence digest. Standard library only; never runs a benchmark."""
import argparse
import csv
import gzip
import importlib
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "docs/perf/p410/results"
CSV_PATH = ROOT / "docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv"
EXPECTED_BASE = "8006a4d6af0750c8dc18bfc0bc71cb5adde7b143"
HEAD_A_B = "d560d26a47bb81b3ce7ecde916b12fa4d3ca3c69"
HEAD_C = "b47bee5076d0a3f6d53230b0148f8862f0d71e8b"
TCRIT = {40: 2.022691, 10: 2.262157}
MIB = 1024 * 1024
TIMING_ARMS = ["sefer", "sefer_rmmin1", "sefer_rm1", "mi"]
GUARD_ARMS = ["sefer", "sefer_rmmin1", "mi"]
JOBS = [
    ("timing", "realloc_x2_cold", "48497064555", HEAD_A_B),
    ("timing", "realloc_x2_warm", "48498280226", HEAD_C),
    ("timing", "realloc_x1p25", "48497064555", HEAD_A_B),
    ("guard", "large", "48497073815", HEAD_A_B),
    ("guard", "large_dense", "48497073815", HEAD_A_B),
    ("guard", "wild", "48497073815", HEAD_A_B),
    ("guard", "phase", "48497073815", HEAD_A_B),
    ("guard", "vecgrow", "48497073815", HEAD_A_B),
]


def require(condition, message):
    if not condition:
        raise SystemExit("P410 digest: " + message)


def fmt(x, digits=4):
    return f"{x:.{digits}f}"


def field(text, label):
    match = re.search(rf"^{re.escape(label)}:\s*(.*?)\s*$", text, re.M)
    return match.group(1) if match else ""


def load_records(raw_path):
    if raw_path.suffix == ".gz":
        return gzip.decompress(raw_path.read_bytes()).decode("utf-8").splitlines()
    return raw_path.read_text(encoding="utf-8").splitlines()


def read_job(kind, scenario, run, expected_head):
    folder = RESULTS / f"{kind}-{scenario}-{run}"
    raw_path = folder / "raw.jsonl"
    if not raw_path.exists():
        raw_path = folder / "raw.jsonl.gz"
    require(raw_path.is_file(), f"missing raw records: {folder.name}")
    machine = (folder / "machine.txt").read_text(encoding="utf-8")
    got_head = field(machine, "git HEAD")
    require(got_head == expected_head, f"{folder.name}: HEAD {got_head!r}, expected {expected_head}")
    require(field(machine, "scenario") == scenario, f"{folder.name}: machine scenario mismatch")
    require(field(machine, "kind") == kind, f"{folder.name}: machine kind mismatch")
    cpu = field(machine, "cpu")
    kernel = field(machine, "kernel") or "not recorded"
    require(bool(cpu), f"{folder.name}: CPU missing")
    reps = 40 if kind == "timing" else 10
    arms = TIMING_ARMS if kind == "timing" else GUARD_ARMS
    expected_n = reps * len(arms)
    require(len([line for line in load_records(raw_path) if line.strip()]) == expected_n,
            f"{folder.name}: wrong raw record count")
    validator_path = Path(__file__).resolve().with_name("p410_slot_validator.py")
    sys.path.insert(0, str(validator_path.parent))
    validator = importlib.import_module("p410_slot_validator")
    if raw_path.suffix == ".gz":
        with tempfile.TemporaryDirectory(prefix="p410-digest-") as temp:
            unpacked = Path(temp) / "raw.jsonl"
            unpacked.write_bytes(gzip.decompress(raw_path.read_bytes()))
            validator.validate(str(unpacked), scenario, kind, reps)
    else:
        validator.validate(str(raw_path), scenario, kind, reps)
    records = [json.loads(line) for line in load_records(raw_path) if line.strip()]
    by = {(row["rep"], row["arm"]): row for row in records}
    require(len(by) == expected_n, f"{folder.name}: duplicate (rep, arm) keys")
    for rep in range(1, reps + 1):
        require({arm for (r, arm) in by if r == rep} == set(arms),
                f"{folder.name}: incomplete arm set at rep {rep}")
    if kind == "timing":
        target = 1 if scenario in ("realloc_x2_cold", "realloc_x2_warm") else 0
        attempts = [by[(rep, "sefer_rmmin1")]["realloc_counters"]["realloc_advice_attempts"]
                    for rep in range(1, reps + 1)]
        require(all(value == target for value in attempts),
                f"{folder.name}: rmmin1 attempt oracle mismatch")
        if scenario.startswith("realloc_x2_"):
            require(all(by[(rep, "sefer_rmmin1")]["realloc_counters"]["realloc_advice_applicable"] is True
                        for rep in range(1, reps + 1)), f"{folder.name}: x2 applicability oracle mismatch")
    return {"kind": kind, "scenario": scenario, "run": run, "folder": folder,
            "head": got_head, "cpu": cpu, "kernel": kernel, "reps": reps,
            "arms": arms, "records": by, "raw": raw_path}


def metric(rec, kind, metric_name):
    if metric_name == "realloc_wall_ns_per_op":
        return rec["realloc_counters"]["realloc_wall_ns"] / rec["ops"]
    if metric_name == "root_ns_per_op":
        return rec["ns_per_op"]
    raise ValueError(metric_name)


def ratio_ci(job, numerator, denominator, metric_name):
    logs = [math.log(metric(job["records"][(rep, numerator)], job["kind"], metric_name) /
                     metric(job["records"][(rep, denominator)], job["kind"], metric_name))
            for rep in range(1, job["reps"] + 1)]
    mean = statistics.fmean(logs)
    half = TCRIT[job["reps"]] * statistics.stdev(logs) / math.sqrt(job["reps"])
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def rss_values(job, arm):
    return [job["records"][(rep, arm)]["peak_rss"] for rep in range(1, job["reps"] + 1)]


def summary_pairs(job):
    if job["kind"] == "timing":
        return [("sefer_rmmin1", "sefer"), ("sefer_rmmin1", "mi"),
                ("sefer_rm1", "sefer"), ("sefer", "mi")]
    pairs = [("sefer_rmmin1", "sefer")]
    if job["scenario"] == "large_dense":
        pairs.append(("sefer_rmmin1", "mi"))
    return pairs


def summarize(job):
    pairs = summary_pairs(job)
    primary = "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"
    comparisons = []
    for a, b in pairs:
        gm, lo, hi = ratio_ci(job, a, b, primary)
        comparisons.append({"num": a, "den": b, "metric": primary, "gm": gm, "lo": lo, "hi": hi,
                            "role": "primary" if (a, b) == ("sefer_rmmin1", "sefer") else "context/evidence"})
        diagnostic = "root_ns_per_op" if job["kind"] == "timing" else "realloc_wall_ns_per_op"
        dgm, dlo, dhi = ratio_ci(job, a, b, diagnostic)
        comparisons.append({"num": a, "den": b, "metric": diagnostic, "gm": dgm, "lo": dlo, "hi": dhi,
                            "role": "diagnostic"})
    base = statistics.median(rss_values(job, "sefer"))
    rss = []
    for arm in job["arms"]:
        med = statistics.median(rss_values(job, arm))
        ratio = med / base
        delta_mib = (med - base) / MIB
        rss.append({"arm": arm, "median_bytes": med, "median_mib": med / MIB,
                    "ratio": ratio, "delta_mib": delta_mib,
                    "breach": ratio > 1.10 and delta_mib > 64})
    job["comparisons"] = comparisons
    job["rss"] = rss
    job["attempt_count"] = (sum(job["records"][(rep, "sefer_rmmin1")]["realloc_counters"]["realloc_advice_attempts"]
                                  for rep in range(1, job["reps"] + 1))
                            if job["kind"] == "timing" else None)


def compare_source_summary(job):
    text = (job["folder"] / "p410_summary.md").read_text(encoding="utf-8")
    # Compare source reducer's point/interval rows at the displayed four decimals.
    source_ratios = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*([^|]+/[^|]+)\s*\|\s*([0-9.]+) \[([0-9.]+);\s*([0-9.]+)\]\s*\|", line)
        if m:
            source_ratios[m.group(1).strip()] = tuple(float(x) for x in m.groups()[1:])
    computed = {}
    for pair in job["comparisons"]:
        if pair["metric"] == ("realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"):
            computed[f"{pair['num']}/{pair['den']}"] = (pair["gm"], pair["lo"], pair["hi"])
    ratio_ok = source_ratios.keys() == computed.keys()
    if ratio_ok:
        ratio_ok = all(tuple(fmt(v) for v in source_ratios[key]) == tuple(fmt(v) for v in computed[key])
                       for key in computed)
    source_rss = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*(sefer|sefer_rmmin1|sefer_rm1|mi)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*(-?[0-9.]+)\s*\|", line)
        if m:
            source_rss[m.group(1)] = tuple(float(x) for x in m.groups()[1:])
    calc_rss = {r["arm"]: (r["median_mib"], r["ratio"], r["delta_mib"]) for r in job["rss"]}
    rss_ok = source_rss.keys() == calc_rss.keys()
    if rss_ok:
        # Preserve each source summary's displayed precision, then compare its numeric
        # parsed value and the correspondingly rounded recomputation at four decimals.
        rss_ok = all((fmt(round(source_rss[k][0], 1), 4) == fmt(round(calc_rss[k][0], 1), 4) and
                      fmt(source_rss[k][1], 4) == fmt(calc_rss[k][1], 4) and
                      fmt(round(source_rss[k][2], 1), 4) == fmt(round(calc_rss[k][2], 1), 4)) for k in calc_rss)
    job["source_match"] = ratio_ok and rss_ok
    job["source_ratio_match"] = ratio_ok
    job["source_rss_match"] = rss_ok
    job["source_source_ratios"] = source_ratios
    job["source_source_rss"] = source_rss


def generated_block(jobs):
    lines = [
        "### Generated P410 measurement digest (recomputed from committed raw records)", "",
        f"Source commits: A/B `{HEAD_A_B}`; C `{HEAD_C}`; shared base `{EXPECTED_BASE}`.",
        "All comparisons are paired within one job/host; different hosts; paired comparisons only within each job.",
        "Primary timing metric is `realloc_counters.realloc_wall_ns / ops`; its independent diagnostic is judge-recorded root `ns_per_op`.",
        "Primary guard metric is root `ns_per_op`; its independent diagnostic is `realloc_wall_ns / ops`. Intervals: paired per-rep log-ratio geometric mean, two-sided Student-t 95%, df=n-1; tcrit=2.022691 (40 pairs) and 2.262157 (10 pairs).", "",
        "| job | CPU | kernel | HEAD | paired reps | metric | ratio | geometric mean [95% interval] | upper <= 1.00 |",
        "|---|---|---|---|---:|---|---|---:|---|",
    ]
    for j in jobs:
        for x in j["comparisons"]:
            flag = "yes" if x["metric"] == ("realloc_wall_ns_per_op" if j["kind"] == "timing" else "root_ns_per_op") and (x["num"], x["den"]) == ("sefer_rmmin1", "sefer") and x["hi"] <= 1.0 else (
                "no" if x["metric"] == ("realloc_wall_ns_per_op" if j["kind"] == "timing" else "root_ns_per_op") and (x["num"], x["den"]) == ("sefer_rmmin1", "sefer") else "n/a")
            lines.append(f"| {j['kind']} / {j['scenario']} / {j['run']} | {j['cpu']} | {j['kernel']} | `{j['head']}` | {j['reps']} | {x['metric']} | {x['num']}/{x['den']} | {fmt(x['gm'])} [{fmt(x['lo'])}; {fmt(x['hi'])}] | {flag} |")
    lines += ["", "| job | arm | median peak RSS (MiB) | ratio vs sefer | delta (MiB) | dual-rule breach |", "|---|---|---:|---:|---:|---|"]
    for j in jobs:
        for r in j["rss"]:
            lines.append(f"| {j['kind']} / {j['scenario']} / {j['run']} | {r['arm']} | {fmt(r['median_mib'],1)} | {fmt(r['ratio'])} | {fmt(r['delta_mib'],1)} | {'YES' if r['breach'] else 'no'} |")
    lines += ["", "| timing job | rmmin1 advice attempts per measured record | total attempts |", "|---|---:|---:|"]
    for j in jobs:
        if j["kind"] == "timing":
            lines.append(f"| {j['scenario']} / {j['run']} | {1 if j['scenario'].startswith('realloc_x2_') else 0} | {j['attempt_count']} |")
    lines += ["", "| guard scenario | primary interval width (upper - lower) |", "|---|---:|"]
    for j in jobs:
        if j["kind"] != "guard":
            continue
        primary = next(x for x in j["comparisons"]
                       if x["metric"] == "root_ns_per_op" and
                       (x["num"], x["den"]) == ("sefer_rmmin1", "sefer"))
        lines.append(f"| {j['scenario']} / {j['run']} | {fmt(primary['hi'] - primary['lo'])} |")
    lines += ["", "Source-summary comparison (primary ratio/interval pairs and RSS values; source display precision is preserved, parsed values compared at four decimals):", ""]
    for j in jobs:
        lines.append(f"- `{j['kind']} / {j['scenario']} / {j['run']}`: primary ratios={'MATCH' if j['source_ratio_match'] else 'MISMATCH'}, RSS={'MATCH' if j['source_rss_match'] else 'MISMATCH'}, overall={'MATCH' if j['source_match'] else 'MISMATCH'}.")
    warm = next(j for j in jobs if j["scenario"] == "realloc_x2_warm")
    warm_context = next(x for x in warm["comparisons"] if x["metric"] == "realloc_wall_ns_per_op" and (x["num"], x["den"]) == ("sefer_rmmin1", "mi"))
    lines += ["", f"Generated observation: warm `sefer_rmmin1/mi` primary upper is {fmt(warm_context['hi'])}; distance above the 1.10 parity reference is {fmt(warm_context['hi'] - 1.10)}."]
    p405 = {"realloc_x2_cold": 1.5506, "realloc_x2_warm": 1.1040, "realloc_x1p25": 0.2848}
    lines.append("Historical P405 ordinary `sefer/mi` primary references (different hosts; descriptive only):")
    for scenario in ("realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"):
        job = next(j for j in jobs if j["scenario"] == scenario)
        ratio = next(x for x in job["comparisons"] if x["metric"] == "realloc_wall_ns_per_op" and (x["num"], x["den"]) == ("sefer", "mi"))
        lines.append(f"- `{scenario}` current {fmt(ratio['gm'])}; P405 historical {fmt(p405[scenario])} (different hosts; no code-effect inference).")
    lines.append("Generated memory interpretation: timing rmmin1 RSS medians are compared with `sefer` in the RSS table; guard rmmin1 RSS deltas are zero at displayed precision. The guard `mi` breach flags compare each arm with base `sefer`; they are not rmmin1 owner-criterion violations.")
    cold = next(j for j in jobs if j["scenario"] == "realloc_x2_cold")
    timing_rss = next(r for r in cold["rss"] if r["arm"] == "sefer_rmmin1")
    base_rss = next(r for r in cold["rss"] if r["arm"] == "sefer")
    lines.append(f"Generated timing-memory observation for cold x2: rmmin1 median {fmt(timing_rss['median_mib'],1)} MiB vs sefer {fmt(base_rss['median_mib'],1)} MiB; delta {fmt(timing_rss['delta_mib'],1)} MiB and ratio {fmt(timing_rss['ratio'],2)} from the small base.")
    lines.append("Failed Run A warm attempt evidence: three files only (`bin.sha256`, `machine.txt`, `status.txt`); first Sefer smoke exited 2 before any measured JSON because the oracle demanded cursor events in a warmed scenario with no refill.")
    lines += ["", "Cross-study context only: P405 warm `rm1/mi` was 0.8318 (about 0.832) on a different host; this is not a same-host effect estimate.", ""]
    return "\n".join(lines)


def write_csv(jobs):
    fields = ["row_type", "kind", "scenario", "run", "source_commit", "base_commit", "cpu", "kernel", "reps",
              "numerator", "denominator", "metric", "geometric_mean", "ci_low", "ci_high", "owner_upper_le_1",
              "arm", "median_peak_rss_mib", "rss_ratio_vs_sefer", "rss_delta_mib", "dual_rule_breach",
              "rmmin1_attempt_total", "source_summary_match"]
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for j in jobs:
            for x in j["comparisons"]:
                primary = x["metric"] == ("realloc_wall_ns_per_op" if j["kind"] == "timing" else "root_ns_per_op")
                is_criterion = primary and (x["num"], x["den"]) == ("sefer_rmmin1", "sefer")
                w.writerow({"row_type":"ratio", "kind":j["kind"], "scenario":j["scenario"], "run":j["run"],
                            "source_commit":j["head"], "base_commit":EXPECTED_BASE, "cpu":j["cpu"], "kernel":j["kernel"], "reps":j["reps"],
                            "numerator":x["num"], "denominator":x["den"], "metric":x["metric"], "geometric_mean":fmt(x["gm"],8),
                            "ci_low":fmt(x["lo"],8), "ci_high":fmt(x["hi"],8), "owner_upper_le_1":str(x["hi"] <= 1.0).lower() if is_criterion else "",
                            "rmmin1_attempt_total":j["attempt_count"] if j["kind"] == "timing" else "", "source_summary_match":str(j["source_match"]).lower()})
            for r in j["rss"]:
                w.writerow({"row_type":"rss", "kind":j["kind"], "scenario":j["scenario"], "run":j["run"],
                            "source_commit":j["head"], "base_commit":EXPECTED_BASE, "cpu":j["cpu"], "kernel":j["kernel"], "reps":j["reps"],
                            "arm":r["arm"], "median_peak_rss_mib":fmt(r["median_mib"],8), "rss_ratio_vs_sefer":fmt(r["ratio"],8),
                            "rss_delta_mib":fmt(r["delta_mib"],8), "dual_rule_breach":str(r["breach"]).lower(),
                            "rmmin1_attempt_total":j["attempt_count"] if j["kind"] == "timing" else "", "source_summary_match":str(j["source_match"]).lower()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-report", type=Path)
    args = parser.parse_args()
    jobs = [read_job(*job) for job in JOBS]
    for job in jobs:
        summarize(job)
        compare_source_summary(job)
        print(f"[source-summary] {job['kind']} {job['scenario']} {job['run']}: primary ratios {job['source_ratio_match']}; RSS {job['source_rss_match']}; MATCH={job['source_match']}")
        require(job["source_match"], f"copied p410_summary.md mismatch for {job['scenario']} {job['run']}")
        print(f"[identity] {job['kind']} {job['scenario']} {job['run']}: HEAD={job['head']} CPU={job['cpu']} kernel={job['kernel']}; different hosts; paired comparisons only within each job")
    block = generated_block(jobs)
    start = "<!-- BEGIN GENERATED P410 RESULTS (docs/perf/p410/p410_results_digest.py, verbatim) -->"
    end = "<!-- END GENERATED P410 RESULTS -->"
    if args.check_report:
        report = args.check_report.read_text(encoding="utf-8")
        match = re.search(re.escape(start) + r"\n(.*?)\n" + re.escape(end), report, re.S)
        require(match is not None, "generated report block markers absent")
        require(match.group(1) == block, "generated report block differs from fresh digest")
        print(f"[check-report] OK: generated block byte-identical in {args.check_report}")
    else:
        write_csv(jobs)
        print(f"[write] {CSV_PATH.relative_to(ROOT)}")
        print(start)
        print(block, end="")
        print(end)


if __name__ == "__main__":
    main()
