#!/usr/bin/env python3
"""Build and verify the cargo-free P350 raw-data board."""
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
REPORT = BASE.parent / "P350_G1_REALLOC_MOVE_ARMS.md"
BOARD_BEGIN = "<!-- board:begin -->"
BOARD_END = "<!-- board:end -->"
RUNS = ("run1", "run2", "run3")
RUN_IDS = ("48108321851", "48108381686", "48108397130")
HEAD = "696fefcd28a094a859274240f11bd7684c5f9e4d"
HOSTS = ("Intel(R) Xeon(R) 6975P-C", "AMD EPYC 7763 64-Core Processor", "AMD EPYC 7763 64-Core Processor")
SCENARIOS = ("grow64", "grow1k", "growmix", "regrow", "wild", "phase", "large")
LABELS = ("b", "rm1", "rm4", "ctl", "mi")
ARMS = {"b": "sefer", "ctl": "sefer", "rm1": "sefer_rm1", "rm4": "sefer_rm4", "mi": "mi"}
PAIRS = (("rm1", "b"), ("rm4", "b"), ("ctl", "b"), ("b", "mi"), ("rm1", "mi"), ("rm4", "mi"))
T = 2.201
HEX = re.compile(r"[0-9a-f]{64}")
CONFIG_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient", "extent", "origins")
GRADIENT = "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, curve: Linear }"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_scalar(path):
    return path.read_text(encoding="ascii").strip()


def validate_record(r, where):
    required = ("rep", "label", "scenario", "arm", "seed", "scale", "checksum", "ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms")
    require(all(k in r for k in required), f"{where}: missing required field")
    require(type(r["checksum"]) is int, f"{where}: invalid checksum")
    require(type(r["rep"]) is int and 1 <= r["rep"] <= 12, f"{where}: invalid rep")
    require(r["label"] in LABELS and r["scenario"] in SCENARIOS, f"{where}: invalid label/scenario")
    require(r["arm"] == ARMS[r["label"]], f"{where}: label/arm mismatch")
    require(r["seed"] == 1 and r["scale"] == 1, f"{where}: seed/scale mismatch")
    for k in ("ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms"):
        require(type(r[k]) in (int, float) and math.isfinite(r[k]) and r[k] >= 0, f"{where}: invalid {k}")
    require(r["ns_per_op"] > 0 and r["peak_rss"] > 0, f"{where}: nonpositive measurement")
    if r["label"] in ("rm1", "rm4"):
        require("thp_config" in r and "fresh_advice_telemetry" in r, f"{where}: rm config/telemetry missing")
        cfg = r["thp_config"]
        require(isinstance(cfg, dict) and all(k in cfg for k in ("requested", "resolved", "process", "config_conflicts_delta", "tuple_conflicts_delta")), f"{where}: malformed thp_config")
        minimum = 1048576 if r["label"] == "rm1" else 4194304
        expected = {"mode": "Always", "min_bytes": minimum, "budget_bytes": 0, "gradient": GRADIENT, "extent": "PayloadPrefix", "origins": "ReallocMoveOnly"}
        for level in ("requested", "resolved", "process"):
            v = cfg[level]
            require(isinstance(v, dict) and tuple(v.keys()) == CONFIG_KEYS, f"{where}: {level} config keys/order mismatch")
            require(v == expected, f"{where}: {level} config mismatch")
        require(cfg["config_conflicts_delta"] == 0 and cfg["tuple_conflicts_delta"] == 0, f"{where}: config/tuple conflicts")
        tele = r["fresh_advice_telemetry"]
        require(isinstance(tele, dict) and all(k in tele for k in ("alloc", "realloc_move")), f"{where}: malformed telemetry")
        for key in ("alloc", "realloc_move"):
            v = tele[key]
            require(isinstance(v, dict) and type(v.get("attempts")) is int and type(v.get("submitted_bytes")) is int and v["attempts"] >= 0 and v["submitted_bytes"] >= 0, f"{where}: invalid {key} telemetry")
            require(v["attempts"] == 0, f"{where}: {key} attempts must be zero")
    else:
        require("thp_config" not in r and "fresh_advice_telemetry" not in r, f"{where}: unexpected config/telemetry")


def load():
    data = []
    for i, run in enumerate(RUNS):
        root = BASE / run
        machine = (root / "machine.txt").read_text(encoding="utf-8")
        machine_lines = machine.splitlines()
        require(f"git HEAD: {HEAD}" in machine_lines, f"{run}: source HEAD mismatch")
        require(f"cpu: {HOSTS[i]} (4 logical cores)" in machine_lines, f"{run}: host/core mismatch")
        require("THP enabled: always [madvise] never" in machine_lines, f"{run}: THP mismatch")
        binary_line = read_scalar(root / "bin.sha256").split()
        require(binary_line and HEX.fullmatch(binary_line[0]) is not None, f"{run}: malformed binary SHA-256")
        binary = binary_line[0]
        raw_path = root / "data/raw.jsonl.gz"
        require(raw_path.is_file(), f"{run}: missing raw gzip")
        with gzip.open(raw_path, "rb") as f:
            raw = f.read()
        raw_gz_bytes = raw_path.stat().st_size
        rawsha = hashlib.sha256(raw).hexdigest()
        rawsha_expected = read_scalar(root / "raw.sha256")
        require(HEX.fullmatch(rawsha_expected) is not None, f"{run}: malformed raw SHA-256")
        rawbytes_text = read_scalar(root / "raw.bytes")
        require(re.fullmatch(r"[0-9]+", rawbytes_text) is not None, f"{run}: malformed raw byte count")
        raw_bytes = int(rawbytes_text)
        require(rawsha == rawsha_expected and len(raw) == raw_bytes, f"{run}: decompressed raw digest/length mismatch")
        records = []
        diagnostics = []
        for n, line in enumerate(raw.splitlines(), 1):
            if line.startswith(b"{"):
                try:
                    r = json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    raise ValueError(f"{run}:{n}: invalid JSON") from e
                require(isinstance(r, dict), f"{run}:{n}: JSON record is not an object")
                validate_record(r, f"{run}:{n}")
                records.append(r)
            else:
                require(re.fullmatch(rb"RESULT [A-Za-z0-9_]+=[^\r\n]+", line) is not None, f"{run}:{n}: invalid diagnostic line")
                diagnostics.append(line)
        require(len(records) == 420, f"{run}: expected 420 JSON records")
        expected = {(rep, scenario, label) for rep in range(1, 13) for scenario in SCENARIOS for label in LABELS}
        seen = [(r["rep"], r["scenario"], r["label"]) for r in records]
        require(len(set(seen)) == 420 and set(seen) == expected, f"{run}: record matrix invalid/duplicate")
        # The required rotating assignment is positional in each repetition/scenario; raw record order is k order.
        by_group = {}
        for r in records:
            by_group.setdefault((r["rep"], r["scenario"]), []).append(r)
        for (rep, scenario), group in by_group.items():
            si = SCENARIOS.index(scenario)
            # Records retain their source position order in the decompressed stream.
            ordered = [r for r in records if r["rep"] == rep and r["scenario"] == scenario]
            first = LABELS.index(ordered[0]["label"])
            for k, r in enumerate(ordered):
                require(r["label"] == LABELS[(first + k) % 5], f"{run}: positional rotation invalid at rep={rep}/{scenario}/k={k}")
            require(first == (rep + si) % 5, f"{run}: positional rotation start invalid at rep={rep}/{scenario}")
        for rep in range(1, 13):
            for scenario in SCENARIOS:
                checks = {r["checksum"] for r in by_group[(rep, scenario)]}
                require(len(checks) == 1, f"{run}: checksum disagreement rep={rep}/{scenario}")
        data.append({"run": run, "id": RUN_IDS[i], "host": HOSTS[i], "head": HEAD, "binary": binary, "rawsha": rawsha, "rawbytes": raw_bytes, "rawgzbytes": raw_gz_bytes, "records": records})
    return data


def render_headline_block(data, ratios, time_counts, bmi, large, rm_records):
    rm1_n = sum(r["label"] == "rm1" for r in rm_records)
    rm4_n = sum(r["label"] == "rm4" for r in rm_records)
    advice_attempts = sum(r["fresh_advice_telemetry"][origin]["attempts"] for r in rm_records for origin in ("alloc", "realloc_move"))
    lines = [
        "### Generated measurement headline",
        "",
        f"Fresh-advice attempts: {advice_attempts} of {len(rm_records)} RM records ({sum(r['fresh_advice_telemetry']['alloc']['attempts'] + r['fresh_advice_telemetry']['realloc_move']['attempts'] for r in rm_records if r['label'] == 'rm1')} of {rm1_n} rm1; {sum(r['fresh_advice_telemetry']['alloc']['attempts'] + r['fresh_advice_telemetry']['realloc_move']['attempts'] for r in rm_records if r['label'] == 'rm4')} of {rm4_n} rm4). These count advice-wrapper attempts only; actual moved-realloc counts and sizes are not measured by these records, so this does not establish whether any realloc moves of at least 1 MiB occurred.",
        "",
        "Outside `large` (18 of 18 run×scenario cells): paired timing-ratio 95% t-interval classifications, with numerator / denominator named; each interval uses 12 pairs:",
    ]
    for pair in (("rm1", "b"), ("rm4", "b"), ("ctl", "b")):
        c = time_counts[pair]
        lines.append(f"- {pair[0]}/{pair[1]}: {c['above']} of 18 above 1; {c['contains']} of 18 contains 1; {c['below']} of 18 below 1.")
    lines += [
        "",
        "Across all 21 of 21 run×scenario cells, b/mi classifications:",
        f"- b/mi: {bmi['above']} of 21 above 1; {bmi['contains']} of 21 contains 1; {bmi['below']} of 21 below 1.",
        "",
        "`large` paired timing ratios (geometric mean [95% CI], numerator / denominator; units are ns/op ratios; two-sided Student-t interval from 12 pairs):",
        "",
        "| Run | rm1/b | rm4/b |",
        "|---|---:|---:|",
    ]
    for d in data:
        vals = [ratios[(d["run"], "large", a, "b")] for a in ("rm1", "rm4")]
        lines.append(f"| {d['run']} | " + " | ".join(f"{g:.4f} [{lo:.4f}; {hi:.4f}]" for g, lo, hi in vals) + " |")
    lines += [
        "",
        "`large` median by run/arm (median of 12 records; units: peak_rss and anon_huge_peak bytes, faults count, kernel_ms milliseconds):",
        "",
        "| Run | Arm | peak_rss (bytes) | anon_huge_peak (bytes) | faults (count) | kernel_ms (ms) |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for d in data:
        for arm in ("b", "rm1", "rm4", "mi"):
            v = large[(d["run"], arm)]
            lines.append(f"| {d['run']} | {arm} | {median_text(v['peak_rss'], 'peak_rss')} | {median_text(v['anon_huge_peak'], 'anon_huge_peak')} | {v['faults']:g} | {v['kernel_ms']:g} |")
    return "\n".join(lines)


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


def paired(values):
    logs = [math.log(x) for x in values]
    mean = statistics.mean(logs)
    sd = statistics.stdev(logs)
    half = T * sd / math.sqrt(len(logs))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def median_text(value, measure):
    if measure in ("peak_rss", "anon_huge_peak") and float(value).is_integer():
        return str(int(value))
    return str(value)


def classify(ci):
    _, lo, hi = ci
    return "below" if hi < 1 else "above" if lo > 1 else "contains"


def render(data):
    ratios = {}
    for d in data:
        lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
        for scenario in SCENARIOS:
            for num, den in PAIRS:
                ratios[(d["run"], scenario, num, den)] = paired([lookup[(rep, scenario, num)]["ns_per_op"] / lookup[(rep, scenario, den)]["ns_per_op"] for rep in range(1, 13)])
            for num in ("rm1", "rm4"):
                ratios[(d["run"], scenario, num, "b", "rss")] = paired([lookup[(rep, scenario, num)]["peak_rss"] / lookup[(rep, scenario, "b")]["peak_rss"] for rep in range(1, 13)])
    rm_records = [r for d in data for r in d["records"] if r["label"] in ("rm1", "rm4")]
    require(len(rm_records) == 504 and sum(r["label"] == "rm1" for r in rm_records) == 252 and sum(r["label"] == "rm4" for r in rm_records) == 252, "RM record totals mismatch")
    time_counts = {}
    for pair in (("rm1", "b"), ("rm4", "b"), ("ctl", "b")):
        counts = {x: 0 for x in ("below", "contains", "above")}
        for d in data:
            for s in SCENARIOS:
                if s != "large":
                    counts[classify(ratios[(d["run"], s, *pair)])] += 1
        time_counts[pair] = counts
    require(time_counts[("rm1", "b")] == {"contains": 17, "below": 0, "above": 1}, "rm1/b classification mismatch")
    require(time_counts[("rm4", "b")] == {"contains": 16, "below": 1, "above": 1}, "rm4/b classification mismatch")
    require(time_counts[("ctl", "b")] == {"contains": 18, "below": 0, "above": 0}, "ctl/b classification mismatch")
    for d in data:
        for arm in ("rm1", "rm4"):
            require(classify(ratios[(d["run"], "large", arm, "b")]) == "below", f"{d['run']} large {arm}/b not wholly below 1")
    bmi = {"above": 0, "contains": 0, "below": 0}
    for d in data:
        for s in SCENARIOS:
            bmi[classify(ratios[(d["run"], s, "b", "mi")])] += 1
    require(bmi == {"above": 16, "contains": 2, "below": 3}, "b/mi classification mismatch")
    large = {}
    for d in data:
        lookup = {(r["rep"], r["scenario"], r["label"]): r for r in d["records"]}
        for arm in ("b", "rm1", "rm4", "mi"):
            large[(d["run"], arm)] = {m: statistics.median(lookup[(rep, "large", arm)][m] for rep in range(1, 13)) for m in ("ns_per_op", "peak_rss", "anon_huge_peak", "faults", "kernel_ms")}
    activation = {a: {origin: {k: sum(r["fresh_advice_telemetry"][origin][k] for r in rm_records if r["label"] == a) for k in ("attempts", "submitted_bytes")} for origin in ("alloc", "realloc_move")} for a in ("rm1", "rm4")}
    for a in ("rm1", "rm4"):
        require(sum(r["label"] == a for r in rm_records) == 252, f"{a} record total mismatch")
        for origin in ("alloc", "realloc_move"):
            require(activation[a][origin] == {"attempts": 0, "submitted_bytes": 0}, f"{a} {origin} aggregate mismatch")
    md = ["# P350 cross-run board", "", "All ratios name numerator / denominator. Time ratios are paired geometric means and two-sided 95% Student-t confidence intervals from 12 paired repetition log ratios (t=2.201); `<1` means faster. RSS ratios use paired peak RSS bytes. `ns_per_op` is nanoseconds/operation; `peak_rss` and `anon_huge_peak` are bytes; `faults` are counts; `kernel_ms` is milliseconds. Every fraction states its numerator and denominator.", "", "The positional label rotation is `labels[(rep + scenario_index + k) % 5]`, labels=(b rm1 rm4 ctl mi), rep=1..12 and k=0..4. Since 12 is not divisible by 5, positions are not exactly balanced.", "", "P350 raw fields include `rep` and `label`. Label mapping: `b`/`ctl`=sefer, `rm1`/`rm4`=named RM arms, `mi`=mimalloc. Source facts: exact BASE_CONFIG in `thp.rs` matches the Sefer static config in `enabled.rs`; `large` is allocation/replacement/free only.", "", "## Run provenance", "", "| Run | Host | Measured HEAD | Run ID (fixed expected CI identity) | Binary SHA-256 | Decompressed raw SHA-256 | Decompressed raw bytes | Compressed raw gzip bytes |", "|---|---|---|---:|---|---|---:|---:|"]
    for d in data:
        md.append(f"| {d['run']} | {d['host']} (4 logical cores; Linux THP `always [madvise] never`) | `{d['head']}` | {d['id']} | `{d['binary']}` | `{d['rawsha']}` | {d['rawbytes']} | {d['rawgzbytes']} |")
    md += ["", "## Paired timing ratios", "", "Each entry: geometric mean [95% CI]; numerator and denominator appear in the column heading.", ""]
    for s in SCENARIOS:
        md += [f"### {s}", "", "| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for d in data:
            vals = [ratios[(d["run"], s, *p)] for p in PAIRS] + [ratios[(d["run"], s, x, "b", "rss")] for x in ("rm1", "rm4")]
            md.append("| " + d["run"] + " | " + " | ".join(f"{g:.4f} [{lo:.4f}; {hi:.4f}]" for g, lo, hi in vals) + " |")
        md.append("")
    md += ["## `large` per-run medians", "", "Median over 12 repetitions per run and label; RSS and anon huge are bytes, not KiB.", "", "| Run | Label | ns_per_op (ns/op) | peak_rss (bytes) | anon_huge_peak (bytes) | faults (count) | kernel_ms (ms) |", "|---|---|---:|---:|---:|---:|---:|"]
    for d in data:
        for a in ("b", "rm1", "rm4", "mi"):
            v = large[(d["run"], a)]
            md.append(f"| {d['run']} | {a} | {v['ns_per_op']:g} | {median_text(v['peak_rss'], 'peak_rss')} | {median_text(v['anon_huge_peak'], 'anon_huge_peak')} | {v['faults']:g} | {v['kernel_ms']:g} |")
    md += ["", "## Fresh-advice activation totals", "", "Telemetry counts fresh-advice attempts (calls) and submitted bytes. Zero attempts establish only that the advice wrapper was not attempted; these records do not measure actual moved-realloc counts or sizes. In particular, zero realloc_move advice attempts do not prove that no realloc moves of at least 1 MiB occurred.", "", "| rm arm | Records | alloc attempts | alloc submitted bytes | realloc_move attempts | realloc_move submitted bytes |", "|---|---:|---:|---:|---:|---:|"]
    for a in ("rm1", "rm4"):
        recs = [r for r in rm_records if r["label"] == a]
        md.append(f"| {a} | {len(recs)} | {activation[a]['alloc']['attempts']} | {activation[a]['alloc']['submitted_bytes']} | {activation[a]['realloc_move']['attempts']} | {activation[a]['realloc_move']['submitted_bytes']} |")
    md += ["", "## Checked verdict facts", "", f"Fresh-advice attempts are zero in all {len(rm_records)} RM records: 0 of {len(rm_records)} overall, 0 of {sum(r['label']=='rm1' for r in rm_records)} rm1 records, and 0 of {sum(r['label']=='rm4' for r in rm_records)} rm4 records; alloc and realloc_move submitted bytes are also zero. This is an advice-activation count only: actual moved-realloc counts and sizes are not measured by these records, so it cannot establish whether any realloc moves of at least 1 MiB occurred.", "", "All 3 of 3 runs have `large` rm1/b and rm4/b time intervals wholly below 1.", "", f"Across 18 of 18 run×scenario cells except `large`, rm1/b classifications are 1 of 18 wholly above, 0 of 18 wholly below, 17 of 18 containing 1; rm4/b are 1 of 18 wholly above, 1 of 18 wholly below, 16 of 18 containing 1; ctl/b are 0 of 18 wholly above, 0 of 18 wholly below, 18 of 18 containing 1.", "", f"Across 21 of 21 run×scenario b/mi cells, {bmi['above']} of 21 intervals are wholly above 1, {bmi['contains']} of 21 contain 1, and {bmi['below']} of 21 are wholly below 1.", ""]
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(("record_type", "run", "host", "head", "run_id", "binary_sha256", "raw_sha256", "raw_bytes", "raw_gzip_bytes", "scenario", "numerator", "denominator", "measure", "geometric_mean", "ci_low", "ci_high", "unit", "label", "median", "attempts", "submitted_bytes", "records"))
    for d in data:
        for s in SCENARIOS:
            for n, den in PAIRS:
                g, lo, hi = ratios[(d["run"], s, n, den)]
                w.writerow(("ratio", d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], s, n, den, "ns_per_op", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", "", ""))
            for n in ("rm1", "rm4"):
                g, lo, hi = ratios[(d["run"], s, n, "b", "rss")]
                w.writerow(("ratio", d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], s, n, "b", "peak_rss", f"{g:.9f}", f"{lo:.9f}", f"{hi:.9f}", "ratio", "", "", "", "", ""))
        for (run, label), metrics in large.items():
            if run == d["run"]:
                for measure, value in metrics.items():
                    unit = {"ns_per_op": "ns/op", "peak_rss": "bytes", "anon_huge_peak": "bytes", "faults": "count", "kernel_ms": "ms"}[measure]
                    w.writerow(("large_median", d["run"], d["host"], d["head"], d["id"], d["binary"], d["rawsha"], d["rawbytes"], d["rawgzbytes"], "large", "", "", measure, "", "", "", unit, label, median_text(value, measure) if measure in ("peak_rss", "anon_huge_peak") else f"{value:g}", "", "", ""))
    for a in ("rm1", "rm4"):
        recs = [r for r in rm_records if r["label"] == a]
        for origin in ("alloc", "realloc_move"):
            attempts = sum(r["fresh_advice_telemetry"][origin]["attempts"] for r in recs)
            submitted = sum(r["fresh_advice_telemetry"][origin]["submitted_bytes"] for r in recs)
            w.writerow(("activation", "all", "", HEAD, "", "", "", "", "", "", "", "", origin, "", "", "", "attempts/bytes", a, "", attempts, submitted, len(recs)))
    return "\n".join(md), out.getvalue(), render_headline_block(data, ratios, time_counts, bmi, large, rm_records)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        outputs = {BASE / "p350_board.md": None, BASE / "p350_board.csv": None, REPORT: None}
        md, csv_text, headline = render(load())
        outputs[BASE / "p350_board.md"] = md
        outputs[BASE / "p350_board.csv"] = csv_text
        with REPORT.open("r", encoding="utf-8", newline="") as f:
            report_text = f.read()
        if args.write:
            outputs[REPORT] = replace_headline_block(report_text, headline)
        else:
            check_headline_block(report_text, headline)
        if args.write:
            for path, text in outputs.items():
                if path == REPORT:
                    path.write_text(text, encoding="utf-8", newline="")
                else:
                    path.write_text(text, encoding="utf-8", newline="")
            print("wrote p350_board.md, p350_board.csv, and report headline block")
        else:
            stale = [p.name for p, text in outputs.items() if p != REPORT and (not p.exists() or p.read_bytes() != text.encode("utf-8") )]
            if stale:
                raise ValueError("generated output differs: " + ", ".join(stale))
            print("p350_board.md, p350_board.csv, and report headline block are current")
    except Exception as exc:
        print(f"p350_board: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
