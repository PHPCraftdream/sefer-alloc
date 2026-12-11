#!/usr/bin/env python3
"""Recompute P419 task #398 phase-1 results from archived, immutable CI cells."""

import csv
import gzip
import hashlib
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile

TCRIT_DF11 = 2.200985
N_REPS = 12
MIB = 1024 * 1024
MAX_RSS = 64 * 1024 * 1024 * 1024
SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase", "large", "vecgrow")
SMALL = set(SCENARIOS[:5])
ARMS = (("feature_off", "sefer"), ("feature_on", "sefer_carve0"),
        ("feature_on", "sefer_carve1"), ("feature_on", "mi"))
OFF, CARVE0, CARVE1, MI = ARMS
FEATURES = {
    "feature_off": "production internals bench-internals alloc-decommit",
    "feature_on": "production internals bench-internals carve-first alloc-decommit",
}


class DigestError(Exception):
    pass


def require(ok, message):
    if not ok:
        raise DigestError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def parse_jsonl(data, label):
    try:
        return [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DigestError(f"{label}: invalid UTF-8/JSONL: {exc}") from exc


def verify_cell(root, scenario):
    folder = root / scenario
    required_files = ("bins.sha256", "build_identity.txt", "machine.txt", "status.txt",
                      "raw.jsonl.gz", "smoke.jsonl.gz", "raw.jsonl.source.sha256",
                      "smoke.jsonl.source.sha256")
    for filename in required_files:
        require((folder / filename).is_file(), f"{scenario}: missing {filename}")
    decompressed = {}
    for name in ("raw.jsonl", "smoke.jsonl"):
        try:
            with gzip.open(folder / (name + ".gz"), "rb") as stream:
                content = stream.read()
        except (OSError, EOFError) as exc:
            raise DigestError(f"{scenario}: cannot decompress {name}.gz: {exc}") from exc
        sidecar = (folder / (name + ".source.sha256")).read_text(encoding="ascii").strip()
        match = re.fullmatch(r"([0-9a-f]{64})  source file: " + re.escape(name), sidecar)
        require(match is not None and match.group(1) == sha256(content),
                f"{scenario}: {name} source SHA-256 sidecar mismatch")
        decompressed[name] = content
    raw_bytes = decompressed["raw.jsonl"]
    smoke_bytes = decompressed["smoke.jsonl"]
    raw = parse_jsonl(raw_bytes, f"{scenario}/raw.jsonl")
    smoke = parse_jsonl(smoke_bytes, f"{scenario}/smoke.jsonl")
    require(len(raw) == 48, f"{scenario}: expected exactly 48 raw records, got {len(raw)}")
    require(len(smoke) == 4, f"{scenario}: expected exactly 4 smoke records, got {len(smoke)}")
    expected_kind = "small" if scenario in SMALL else "guard"
    for row in raw:
        require(row.get("scenario") == scenario, f"{scenario}: raw scenario mismatch")
    for row in smoke:
        pair = (row.get("binary_mode"), row.get("arm"))
        require(pair in ARMS and row.get("scenario") == scenario,
                f"{scenario}: smoke record has unexpected scenario/arm/mode: {pair}")
        require(isinstance(row.get("peak_rss"), (int, float)) and row["peak_rss"] > 0,
                f"{scenario}: smoke peak_rss missing/nonpositive")
        mode, arm = pair
        requested, resolved = row.get("carve_first_requested"), row.get("carve_first_resolved")
        want = {"sefer": False, "sefer_carve0": False, "sefer_carve1": True}.get(arm) if mode == "feature_on" else None
        require(requested is want and resolved is want,
                f"{scenario}: smoke {mode}/{arm} requested/resolved readback mismatch: "
                f"{requested!r}/{resolved!r}, expected {want!r}")
        if want is None:
            require(row.get("carve_first_readback_scope") == "not_applicable_binary_or_arm",
                    f"{scenario}: smoke {mode}/{arm} n/a readback scope mismatch")
    require({(r.get("binary_mode"), r.get("arm")) for r in smoke} == set(ARMS),
            f"{scenario}: smoke does not contain each required arm exactly once")
    require(len({(r.get("binary_mode"), r.get("arm")) for r in smoke}) == 4,
            f"{scenario}: duplicate smoke arm")

    binary_hashes = {}
    for line in (folder / "bins.sha256").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})\s+\S*/(judge_off|judge_on)", line.strip())
        require(m is not None, f"{scenario}: malformed binary hash line: {line!r}")
        require(m.group(2) not in binary_hashes, f"{scenario}: duplicate {m.group(2)} binary hash")
        binary_hashes[m.group(2)] = m.group(1)
    require(set(binary_hashes) == {"judge_off", "judge_on"},
            f"{scenario}: expected hashes for judge_off and judge_on")
    require(binary_hashes["judge_off"] != binary_hashes["judge_on"],
            f"{scenario}: expected two distinct executable hashes")
    identities = {}
    for line in (folder / "build_identity.txt").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"binary_mode (judge_off|judge_on)=(feature_off|feature_on)", line.strip())
        require(m is not None, f"{scenario}: malformed build identity line: {line!r}")
        require(m.group(1) not in identities, f"{scenario}: duplicate build identity")
        identities[m.group(1)] = m.group(2)
    require(identities == {"judge_off": "feature_off", "judge_on": "feature_on"},
            f"{scenario}: build identity mapping mismatch")
    mode_hashes = {identities[name]: binary_hashes[name] for name in binary_hashes}
    require(set(mode_hashes) == set(FEATURES) and len(set(mode_hashes.values())) == 2,
            f"{scenario}: mode-to-binary hash mapping is not two distinct binaries")

    machine = (folder / "machine.txt").read_text(encoding="utf-8")
    require(re.search(r"^kind:\s*" + re.escape(expected_kind) + r"\s*$", machine, re.M) is not None,
            f"{scenario}: machine.txt kind does not match slot cell")
    require(re.search(r"^scenario:\s*" + re.escape(scenario) + r"\s*$", machine, re.M) is not None,
            f"{scenario}: machine.txt scenario does not match slot cell")
    commit_match = re.search(r"^git HEAD:\s*([0-9a-f]{40,64})\s*$", machine, re.M)
    cpu_match = re.search(r"^cpu:\s*(.*?)\s+\((\d+) logical cores\)\s*$", machine, re.M)
    os_match = re.search(r"^kernel:\s*(.*?)\s*$", machine, re.M)
    require(commit_match and cpu_match and os_match, f"{scenario}: machine identity fields incomplete")
    identity = {"commit": commit_match.group(1), "cpu": cpu_match.group(1),
                "cores": int(cpu_match.group(2)), "os": os_match.group(1),
                "binary_hashes": mode_hashes, "raw_sha256": sha256(raw_bytes),
                "smoke_sha256": sha256(smoke_bytes), "raw": raw, "smoke": smoke,
                "kind": expected_kind}
    for row in raw + smoke:
        require(row.get("binary_mode") in FEATURES, f"{scenario}: unknown binary_mode")
        require(row.get("peak_rss") >= 10 * MIB and row.get("peak_rss") <= MAX_RSS,
                f"{scenario}: peak_rss outside 10 MiB..64 GiB")
    return identity


def validate_with_slot_validator(script, folder, scenario, kind):
    with tempfile.TemporaryDirectory(prefix="p419-validation-") as temporary:
        raw_temp = pathlib.Path(temporary) / "raw.jsonl"
        with gzip.open(folder / "raw.jsonl.gz", "rb") as source:
            raw_temp.write_bytes(source.read())
        result = subprocess.run([sys.executable, "-B", "-I", str(script), str(raw_temp),
                                 scenario, kind, str(N_REPS)], capture_output=True, text=True)
        verdict = (result.stdout + result.stderr).strip()
        require(result.returncode == 0,
                f"{scenario}: slot validator returned {result.returncode}: {verdict}")
        return verdict


def ratio_ci(by, numerator, denominator):
    logs = [math.log(by[(rep, *numerator)]["ns_per_op"] /
                     by[(rep, *denominator)]["ns_per_op"])
            for rep in range(1, N_REPS + 1)]
    mean_log = statistics.fmean(logs)
    half = TCRIT_DF11 * statistics.stdev(logs) / math.sqrt(N_REPS)
    return math.exp(mean_log), math.exp(mean_log - half), math.exp(mean_log + half)


def cell_stats(scenario, data, verdict):
    by = {}
    for row in data["raw"]:
        key = (row["rep"], row["binary_mode"], row["arm"])
        require(key not in by, f"{scenario}: duplicate raw record {key}")
        by[key] = row
    require(len(by) == 48, f"{scenario}: expected exactly 48 unique raw records")
    for pair in ARMS:
        reps = [key[0] for key in by if key[1:] == pair]
        require(sorted(reps) == list(range(1, 13)) and len(reps) == 12,
                f"{scenario}: {pair} must have reps 1..12 exactly once")
    comparisons = {
        "primary": (CARVE1, OFF),
        "carve0_vs_off": (CARVE0, OFF),
        "carve1_vs_carve0": (CARVE1, CARVE0),
        "carve1_vs_mi": (CARVE1, MI),
        "control_off_sefer_vs_mi": (OFF, MI),
    }
    ratios = {name: ratio_ci(by, *pair) for name, pair in comparisons.items()}
    primary_ok = ratios["primary"][2] < 1.0 and ratios["control_off_sefer_vs_mi"][1] <= 1.0 <= ratios["control_off_sefer_vs_mi"][2]
    guard_ok = (scenario not in SMALL and
                ratios["primary"][1] <= 1.0 <= ratios["primary"][2] and
                ratios["carve1_vs_carve0"][1] <= 1.0 <= ratios["carve1_vs_carve0"][2])
    rss = {}
    baseline = statistics.median(by[(rep, *OFF)]["peak_rss"] for rep in range(1, 13))
    for pair in ARMS:
        median = statistics.median(by[(rep, *pair)]["peak_rss"] for rep in range(1, 13))
        rss[pair] = {"median_bytes": median, "median_mib": median / MIB,
                     "ratio": median / baseline, "delta_mib": (median - baseline) / MIB}
    carve_values = [by[(rep, *CARVE1)]["carve_first_counters"][
        "carve_first_blocks_before_first_discovery"] for rep in range(1, 13)]
    activation_ok = all(value > 0 for value in carve_values) if scenario in SMALL else True
    rss_breach = (scenario in SMALL and rss[CARVE1]["ratio"] > 1.10 and
                  rss[CARVE1]["delta_mib"] > 64.0)
    return {"ratios": ratios, "rss": rss, "activation": carve_values,
            "time_primary_ok": primary_ok, "rss_breach": rss_breach,
            "activation_ok": activation_ok, "guard_ok": guard_ok,
            "verdict": verdict}


def fmt_interval(value):
    return f"{value[0]:.4f} [{value[1]:.4f}, {value[2]:.4f}]"


def truth(value):
    return "true" if value else "false"


def render_markdown(cells):
    lines = [
        "<!-- BEGIN GENERATED P419 CARVE-FIRST SLOT RESULTS -->",
        "## P419 carve-first slot results (phase 2)", "",
        "Seven independent CI jobs; 12 paired repetitions per required arm and four arms per job. Each timing ratio is the geometric mean of per-repetition `ns_per_op` numerator / denominator, with a two-sided 95% Student-t interval on log ratios (n = 12, df = 11, tcrit = 2.200985). Bench-internals instrumentation overhead is included; these are not uninstrumented performance claims.", "",
        "| Scenario | CI run | Slot commit | CPU / OS | Feature-off binary (features; SHA-256) | Feature-on binary (features; SHA-256) |",
        "|---|---:|---|---|---|---|",
    ]
    run_id = {"grow64": "48762551961", "growmix": "48762551961", "regrow": "48762551961",
               "wild": "48762551961", "phase": "48762551961", "large": "48762560877",
               "vecgrow": "48762560877"}
    for scenario, data, stats in cells:
        off_hash = data["binary_hashes"]["feature_off"]
        on_hash = data["binary_hashes"]["feature_on"]
        off = f"`{FEATURES['feature_off']}`; `{off_hash}`"
        on = f"`{FEATURES['feature_on']}`; `{on_hash}`"
        lines.append(f"| {scenario} | {run_id[scenario]} | `{data['commit']}` | {data['cpu']} / {data['os']} | {off} | {on} |")
    lines += ["", "Timing ratios are calculated from per-repetition numerator / denominator. `time_primary_ok` is the preregistered growth rule only: candidate `sefer_carve1[feature_on]` / baseline `sefer[feature_off]` interval entirely below 1 AND the feature-off sefer / mi control interval includes 1. For guards, `guard_ok` is true only if BOTH candidate / feature-off-sefer and candidate / feature-on-carve0 intervals include 1; the feature-on `sefer_carve0` arm is the same-feature build control. The mi arm is context, not a measurement-noise control. There is no separate same-arm feature-off noise floor in these cells. Small-cell `guard_ok` is false by scope.", "",
              "| Scenario | Candidate / feature-off sefer (ratio; 95% CI) | Carve0 / feature-off sefer (ratio; 95% CI) | Candidate / carve0 (ratio; 95% CI) | Candidate / mi (ratio; 95% CI) | Feature-off sefer / mi context (ratio; 95% CI) | time_primary_ok | guard_ok | rss_breach | activation_ok |", "|---|---:|---:|---:|---:|---:|---|---|---|---|"]
    for scenario, data, stats in cells:
        r = stats["ratios"]
        lines.append(f"| {scenario} | {fmt_interval(r['primary'])} | {fmt_interval(r['carve0_vs_off'])} | {fmt_interval(r['carve1_vs_carve0'])} | {fmt_interval(r['carve1_vs_mi'])} | {fmt_interval(r['control_off_sefer_vs_mi'])} | {truth(stats['time_primary_ok'])} | {truth(stats['guard_ok'])} | {truth(stats['rss_breach'])} | {truth(stats['activation_ok'])} |")
    lines += ["", "Peak RSS values are medians in MiB (peak_rss bytes / 1,048,576). RSS ratio is arm median / feature-off sefer median; RSS delta is arm median minus feature-off sefer median, in MiB. `rss_breach` applies only to the five small scenarios and is true only if candidate / baseline median RSS ratio > 1.10 AND candidate-minus-baseline median RSS delta > 64 MiB. Guard cells have no separate memory criterion and are false by scope.", "",
              "| Scenario | Arm (binary mode) | Median peak RSS (MiB) | Median RSS ratio (arm / feature-off sefer) | Median RSS delta (arm - feature-off sefer, MiB) |", "|---|---|---:|---:|---:|"]
    arm_labels = {OFF: "sefer (feature_off)", CARVE0: "sefer_carve0 (feature_on)",
                  CARVE1: "sefer_carve1 (feature_on)", MI: "mi (feature_on)"}
    for scenario, data, stats in cells:
        for pair in ARMS:
            item = stats["rss"][pair]
            lines.append(f"| {scenario} | {arm_labels[pair]} | {item['median_mib']:.1f} | {item['ratio']:.4f} | {item['delta_mib']:.1f} |")
    lines += ["", "True-arm timed-window activation values below are `carve_first_blocks_before_first_discovery`, one value per rep 1 through 12. Each small-cell value must be positive. Guard cells have no activation criterion. Validator verdicts are the complete output from the existing slot validator run on each cell's decompressed archived raw records.", "",
              "| Scenario | True-arm timed-window delta by rep 1..12 | activation_ok | Existing validator complete verdict |", "|---|---|---|---|"]
    for scenario, data, stats in cells:
        values = ", ".join(str(value) for value in stats["activation"])
        lines.append(f"| {scenario} | `{values}` | {truth(stats['activation_ok'])} | `{stats['verdict']}` |")
    lines += ["", "<!-- END GENERATED P419 CARVE-FIRST SLOT RESULTS -->"]
    return "\n".join(lines) + "\n"


def write_csv(path, cells):
    fields = ["scenario", "kind", "slot_commit_sha", "cpu", "logical_cores", "os",
              "repetitions_per_arm", "raw_records", "smoke_records", "raw_source_sha256",
              "smoke_source_sha256", "feature_off_binary_sha256", "feature_off_features",
              "feature_off_identity", "feature_on_binary_sha256", "feature_on_features",
              "feature_on_identity", "ci_run_id", "primary_candidate_over_feature_off_sefer_ratio",
              "primary_ratio_95ci_low", "primary_ratio_95ci_high",
              "feature_on_carve0_over_feature_off_sefer_ratio",
              "carve0_over_sefer_ratio_95ci_low", "carve0_over_sefer_ratio_95ci_high",
              "candidate_over_feature_on_carve0_ratio",
              "candidate_over_carve0_ratio_95ci_low", "candidate_over_carve0_ratio_95ci_high",
              "candidate_over_mi_ratio", "mi_ratio_95ci_low", "mi_ratio_95ci_high",
              "feature_off_sefer_over_mi_control_ratio", "control_ratio_95ci_low", "control_ratio_95ci_high",
              "sefer_feature_off_median_peak_rss_MiB", "sefer_carve0_feature_on_median_peak_rss_MiB",
              "sefer_carve1_feature_on_median_peak_rss_MiB", "mi_feature_on_median_peak_rss_MiB",
              "sefer_feature_off_median_rss_ratio_vs_feature_off_sefer",
              "sefer_feature_off_median_rss_delta_vs_feature_off_sefer_MiB",
              "sefer_carve0_feature_on_median_rss_ratio_vs_feature_off_sefer",
              "sefer_carve0_feature_on_median_rss_delta_vs_feature_off_sefer_MiB",
              "sefer_carve1_feature_on_median_rss_ratio_vs_feature_off_sefer",
              "sefer_carve1_feature_on_median_rss_delta_vs_feature_off_sefer_MiB",
              "mi_feature_on_median_rss_ratio_vs_feature_off_sefer",
              "mi_feature_on_median_rss_delta_vs_feature_off_sefer_MiB",
              "smoke_arm_modes", "smoke_readbacks",
              "carve1_minus_feature_off_sefer_median_rss_delta_MiB",
              "carve1_timed_window_blocks_before_first_discovery_by_rep_1_to_12",
              "time_primary_ok", "rss_breach", "rss_breach_scope", "activation_ok", "guard_ok", "validator_verdict"]
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for scenario, data, stats in cells:
            r, rss = stats["ratios"], stats["rss"]
            row = {"scenario": scenario, "kind": data["kind"], "slot_commit_sha": data["commit"],
                   "cpu": data["cpu"], "logical_cores": data["cores"], "os": data["os"],
                   "repetitions_per_arm": N_REPS, "raw_records": 48, "smoke_records": 4,
                   "raw_source_sha256": data["raw_sha256"], "smoke_source_sha256": data["smoke_sha256"],
                   "feature_off_binary_sha256": data["binary_hashes"]["feature_off"],
                   "feature_off_features": FEATURES["feature_off"],
                   "feature_off_identity": "judge_off=feature_off",
                   "feature_on_binary_sha256": data["binary_hashes"]["feature_on"],
                   "feature_on_features": FEATURES["feature_on"],
                   "feature_on_identity": "judge_on=feature_on",
                   "ci_run_id": "48762551961" if scenario in SMALL else "48762560877",
                   "primary_candidate_over_feature_off_sefer_ratio": f"{r['primary'][0]:.8f}",
                   "primary_ratio_95ci_low": f"{r['primary'][1]:.8f}", "primary_ratio_95ci_high": f"{r['primary'][2]:.8f}",
                   "feature_on_carve0_over_feature_off_sefer_ratio": f"{r['carve0_vs_off'][0]:.8f}",
                   "carve0_over_sefer_ratio_95ci_low": f"{r['carve0_vs_off'][1]:.8f}",
                   "carve0_over_sefer_ratio_95ci_high": f"{r['carve0_vs_off'][2]:.8f}",
                   "candidate_over_feature_on_carve0_ratio": f"{r['carve1_vs_carve0'][0]:.8f}",
                   "candidate_over_carve0_ratio_95ci_low": f"{r['carve1_vs_carve0'][1]:.8f}",
                   "candidate_over_carve0_ratio_95ci_high": f"{r['carve1_vs_carve0'][2]:.8f}",
                   "candidate_over_mi_ratio": f"{r['carve1_vs_mi'][0]:.8f}", "mi_ratio_95ci_low": f"{r['carve1_vs_mi'][1]:.8f}",
                   "mi_ratio_95ci_high": f"{r['carve1_vs_mi'][2]:.8f}",
                   "feature_off_sefer_over_mi_control_ratio": f"{r['control_off_sefer_vs_mi'][0]:.8f}",
                   "control_ratio_95ci_low": f"{r['control_off_sefer_vs_mi'][1]:.8f}",
                   "control_ratio_95ci_high": f"{r['control_off_sefer_vs_mi'][2]:.8f}",
                   "smoke_arm_modes": ";".join(f"{row['binary_mode']}/{row['arm']}" for row in data["smoke"]),
                   "smoke_readbacks": ";".join(
                       f"{row['arm']}={row['carve_first_requested']}/{row['carve_first_resolved']}"
                       for row in data["smoke"]),
                   "carve1_minus_feature_off_sefer_median_rss_delta_MiB": f"{rss[CARVE1]['delta_mib']:.4f}",
                   "carve1_timed_window_blocks_before_first_discovery_by_rep_1_to_12": ";".join(map(str, stats["activation"])),
                   "time_primary_ok": truth(stats["time_primary_ok"]), "rss_breach": truth(stats["rss_breach"]),
                   "rss_breach_scope": "small_dual_threshold" if scenario in SMALL else "not_applicable_guard",
                   "activation_ok": truth(stats["activation_ok"]), "guard_ok": truth(stats["guard_ok"]),
                   "validator_verdict": stats["verdict"]}
            for pair, column in zip(ARMS, ("sefer_feature_off_median_peak_rss_MiB",
                    "sefer_carve0_feature_on_median_peak_rss_MiB", "sefer_carve1_feature_on_median_peak_rss_MiB",
                    "mi_feature_on_median_peak_rss_MiB")):
                row[column] = f"{rss[pair]['median_mib']:.4f}"
                ratio_column = column.replace("median_peak_rss_MiB", "median_rss_ratio_vs_feature_off_sefer")
                delta_column = column.replace("median_peak_rss_MiB", "median_rss_delta_vs_feature_off_sefer_MiB")
                row[ratio_column] = f"{rss[pair]['ratio']:.8f}"
                row[delta_column] = f"{rss[pair]['delta_mib']:.4f}"
            writer.writerow(row)


def main():
    here = pathlib.Path(__file__).resolve().parent
    archive = here / "results"
    require({item.name for item in archive.iterdir() if item.is_dir()} == set(SCENARIOS),
            "archive must contain exactly the seven required scenario directories")
    validator = here / "p419_slot_validator.py"
    cells = []
    defect_candidates = []
    for scenario in SCENARIOS:
        data = verify_cell(archive, scenario)
        verdict = validate_with_slot_validator(validator, archive / scenario, scenario, data["kind"])
        stats = cell_stats(scenario, data, verdict)
        # Validator/schema agreement is the artifact-defect check: any difference fails closed.
        if len(data["raw"]) != 48 or not verdict.startswith("validation ok: 48 records"):
            defect_candidates.append(scenario)
        cells.append((scenario, data, stats))
    require(not defect_candidates, "artifact/schema defect candidate: " + ", ".join(defect_candidates))
    require(len({data["commit"] for _, data, _ in cells}) == 1,
            "artifact defect candidate: job commit SHAs differ across the seven-cell slot")
    summary_csv = here.parent / "P419_CARVE_FIRST_SLOT_RESULTS_summary.csv"
    summary_md = here.parent / "P419_CARVE_FIRST_SLOT_RESULTS_generated.md"
    write_csv(summary_csv, cells)
    markdown = render_markdown(cells)
    summary_md.write_text(markdown, encoding="utf-8", newline="\n")
    print(f"P419 result digest: validated 7 jobs, 48 raw records/job, 4 smoke rows/job, 12 reps/arm.")
    print("Artifact defect check: no mismatch found between raw records and the existing slot schema/validator.")
    print(f"CSV: {summary_csv.name}")
    print(f"Generated Markdown: {summary_md.name}")
    print(markdown)


if __name__ == "__main__":
    try:
        main()
    except (DigestError, OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"p419_results_digest: {error}")
