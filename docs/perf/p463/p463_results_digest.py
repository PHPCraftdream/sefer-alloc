#!/usr/bin/env python3
"""Generate P463's measurement-only summary from the committed raw archive."""
import csv
import io
import json
import math
import statistics
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results" / "p463-large_dense.tar.gz"
CSV_PATH = ROOT / "P463_RESULTS_summary.csv"
REPORT = ROOT / "P463_RESULTS.md"
START = "<!-- P463 GENERATED START -->"
END = "<!-- P463 GENERATED END -->"
ARMS = ("sefer", "mi")
FULL_SOURCE_SHA = "3c16a95c4681af3742a114990db53f79f488fa83"
SLOT_COMMIT = "a3765bc0bae63d7d19370f369c56d51309eebda4"
RUNNER = "ubuntu-latest"
FEATURES = "production internals; G1_TOUCH_DIAG=1"
CPU_IDENTITY = "not recorded"
OS_IDENTITY = "ubuntu-latest runner; exact distro/kernel not recorded"
REPETITIONS = 10
PHASES = ("initial_wave", "replacement_1000", "replacement_2000", "replacement_3000", "replacement_4000", "replacement_5000", "final_free", "post_final_readout")
FIELDS = ("minflt", "majflt", "utime_us", "stime_us")
RSS_FIELDS = ("peak_rss", "end_rss", "anon_huge_peak", "anon_huge_end")
REPLACEMENT_PHASES = PHASES[1:6]

class Invalid(ValueError):
    pass

def need(ok, message):
    if not ok:
        raise Invalid(message)

def read_archive(path=ARCHIVE):
    with tarfile.open(path, "r:gz") as tf:
        names = set(tf.getnames())
        need("records.jsonl" in names, "archive lacks records.jsonl")
        records = [json.loads(line) for line in tf.extractfile("records.jsonl").read().decode("utf-8").splitlines()]
        outputs = {}
        for arm in ARMS:
            for rep in range(1, 11):
                name = f"large_dense_{arm}_rep{rep}.stdout"
                need(name in names, "missing judge stdout: " + name)
                rows = [line for line in tf.extractfile(name).read().decode("utf-8").splitlines() if line.startswith("{")]
                need(len(rows) == 1, "judge JSON missing or ambiguous: " + name)
                outputs[(arm, rep)] = json.loads(rows[0])
    validate(records, outputs)
    return records, outputs

def validate(records, outputs):
    need(len(records) == 20, "expected 20 normalized records")
    need(len(outputs) == 20, "expected 20 judge outputs")
    seen = set()
    for row in records:
        arm, rep = row.get("arm"), row.get("rep")
        need(arm in ARMS and type(rep) is int and 1 <= rep <= 10, "invalid arm/repetition")
        need((arm, rep) not in seen, "duplicate arm/repetition")
        seen.add((arm, rep))
        need(row.get("scenario") == "large_dense" and row.get("scale") == 1, "wrong workload identity")
        need(row.get("exit_status") == 0 and row.get("ops") == 10374, "invalid judge status/operation count")
        phase = row.get("phase", {})
        spans = phase.get("intervals")
        need(phase.get("scope") == "whole_process_timer_window" and phase.get("range_attribution") == "not_collected", "invalid phase scope")
        need(type(spans) is list and len(spans) == len(PHASES), "invalid phase count")
        for interval in spans:
            delta = interval.get("delta", {})
            need(set(delta) == set(FIELDS), "invalid phase counters")
            for field in FIELDS:
                need(type(delta[field]) is int and delta[field] >= 0, "invalid numeric phase counter")
        o = outputs[(arm, rep)]
        need(o.get("arm") == arm and o.get("scenario") == "large_dense" and o.get("ops") == 10374, "judge output identity mismatch")
        archived_phase = o.get("p455_phase_accounting")
        need(type(archived_phase) is dict, "judge output lacks p455_phase_accounting")
        need(set(archived_phase) == {"scope", "intervals", "sampler_rule", "range_attribution"}, "invalid archived phase accounting keys")
        need(phase == archived_phase, "normalized phase accounting differs from archived judge stdout")
        for key in RSS_FIELDS:
            need(type(o.get(key)) is int and o[key] >= 0, "invalid judge metric " + key)
        need(o["anon_huge_peak"] <= o["peak_rss"], "anonymous huge-page peak exceeds peak RSS")
        for key in ("ns_per_op", "ns_per_op_raw", "user_ms", "kernel_ms", "faults"):
            need(type(o.get(key)) in (int, float) and o[key] >= 0, "invalid judge metric " + key)
    need(len(seen) == 20, "incomplete arm/repetition set")

def median(records, outputs, arm, metric, phase_index=None):
    if phase_index is not None:
        vals = [r["phase"]["intervals"][phase_index]["delta"][metric] for r in records if r["arm"] == arm]
    elif metric in FIELDS:
        raise Invalid("phase index required for resource counter")
    else:
        vals = [outputs[(arm, r)][metric] for r in range(1, 11)]
    need(len(vals) == 10, "expected ten observations per arm")
    return statistics.median(vals)

def ratio(numerator, denominator, label):
    need(type(numerator) in (int, float) and numerator >= 0, "invalid ratio numerator: " + label)
    need(type(denominator) in (int, float) and denominator > 0, "invalid ratio denominator: " + label)
    value = 100 * numerator / denominator
    need(value >= 0, "invalid ratio result: " + label)
    return value

def replacement_totals(records, arm, metric):
    need(metric in ("faults", "stime_us"), "invalid replacement-share metric")
    numerator = denominator = 0
    arm_records = [r for r in records if r["arm"] == arm]
    need(len(arm_records) == 10, "expected ten replacement-share repetitions")
    for record in arm_records:
        for phase, interval in zip(PHASES, record["phase"]["intervals"]):
            value = interval["delta"]["minflt"] + interval["delta"]["majflt"] if metric == "faults" else interval["delta"]["stime_us"]
            denominator += value
            if phase in REPLACEMENT_PHASES:
                numerator += value
    need(0 <= numerator <= denominator, "invalid replacement-share totals")
    return numerator, denominator

def render(records, outputs):
    csvbuf = io.StringIO(newline="")
    writer = csv.writer(csvbuf, lineterminator="\n")
    writer.writerow(("run_id", "arm", "phase", "metric", "median", "unit", "numerator", "denominator", "percentage", "slot_commit", "measured_main_source_sha", "runner", "features", "cpu_identity", "os_identity", "repetitions_per_arm"))
    def emit(row):
        writer.writerow((*row, SLOT_COMMIT, FULL_SOURCE_SHA, RUNNER, FEATURES, CPU_IDENTITY, OS_IDENTITY, REPETITIONS))
    for arm in ARMS:
        for i, phase in enumerate(PHASES):
            for metric, unit in (("minflt", "faults"), ("majflt", "faults"), ("utime_us", "us"), ("stime_us", "us")):
                emit(("49735298774", arm, phase, metric, f"{median(records, outputs, arm, metric, i):.1f}", unit, "", "", ""))
        for metric, unit in (("ns_per_op", "ns/op"), ("ns_per_op_raw", "ns/op"), ("user_ms", "ms"), ("kernel_ms", "ms"), ("faults", "faults")):
            emit(("49735298774", arm, "judge_timer_window", metric, f"{median(records, outputs, arm, metric):.4f}", unit, "", "", ""))
        for metric in RSS_FIELDS:
            value = median(records, outputs, arm, metric)
            emit(("49735298774", arm, "judge_timer_window", metric, f"{value:.1f}", "bytes", "", "", ""))
            emit(("49735298774", arm, "judge_timer_window", metric + "_MiB", f"{value / (1024**2):.4f}", "MiB", "", "", ""))
        huge = median(records, outputs, arm, "anon_huge_peak")
        peak = median(records, outputs, arm, "peak_rss")
        huge_share = ratio(huge, peak, arm + " anon_huge_peak/peak_rss")
        emit(("49735298774", arm, "judge_timer_window", "anon_huge_peak_share_of_peak_rss", f"{huge_share:.2f}", "%", f"{huge:.1f} bytes", f"{peak:.1f} bytes", f"{huge:.1f}/{peak:.1f} bytes"))
        for metric, unit in (("faults", "faults"), ("stime_us", "us")):
            num, den = replacement_totals(records, arm, metric)
            pct = ratio(num, den, arm + " replacement " + metric)
            emit(("49735298774", arm, "replacement_phases", "replacement_share_" + metric, f"{pct:.2f}", "%", f"{num} {unit}", f"{den} {unit}", f"{num}/{den} {unit}"))
    sefer_wall = median(records, outputs, "sefer", "ns_per_op")
    mi_wall = median(records, outputs, "mi", "ns_per_op")
    sefer_sys = median(records, outputs, "sefer", "kernel_ms")
    mi_sys = median(records, outputs, "mi", "kernel_ms")
    wall_gap_us = (sefer_wall - mi_wall) * 10374 / 1000
    system_gap_us = (sefer_sys - mi_sys) * 1000
    need(wall_gap_us > 0 and system_gap_us >= 0, "unexpected wall/system gap direction")
    share = ratio(system_gap_us, wall_gap_us, "system-time gap / corrected wall-time gap")
    wall_ratio = ratio(sefer_wall - mi_wall, mi_wall, "corrected wall-time gap vs mi")
    emit(("49735298774", "sefer-minus-mi", "judge_timer_window", "corrected_wall_gap_vs_mi", f"{wall_ratio:.2f}", "%", f"{sefer_wall-mi_wall:.4f} ns/op", f"mi {mi_wall:.4f} ns/op", f"{(sefer_wall-mi_wall):.4f}/{mi_wall:.4f} ns/op"))
    emit(("49735298774", "sefer-minus-mi", "judge_timer_window", "system_time_share_of_corrected_wall_gap", f"{share:.2f}", "%", f"{system_gap_us:.1f} us system-time difference", f"{wall_gap_us:.1f} us corrected wall-time difference", f"{system_gap_us:.1f}/{wall_gap_us:.1f} us"))
    csv_text = csvbuf.getvalue()
    lines = [START, "## Generated measurement tables", "", "Medians of 10 repetitions per arm. Phase values are `getrusage` deltas in the judge's whole-process phase boundaries; wall-time values are the judge's sampler-corrected `ns_per_op`. The separate `ns_per_op_raw` includes the judge's sampler window.", "", "| Arm | Phase | Minor faults (median) | Major faults (median) | User CPU (µs, median) | System CPU (µs, median) |", "|---|---|---:|---:|---:|---:|"]
    for arm in ARMS:
        for i, phase in enumerate(PHASES):
            lines.append(f"| {arm} | {phase} | {median(records, outputs, arm, 'minflt', i):.1f} | {median(records, outputs, arm, 'majflt', i):.1f} | {median(records, outputs, arm, 'utime_us', i):.1f} | {median(records, outputs, arm, 'stime_us', i):.1f} |")
    # Emit RSS and replacement-share tables from archive-derived records.
    lines += ["", "### Judge RSS and anonymous huge-page residency", "", "Medians across 10 repetitions; MiB uses 1,048,576 bytes.", "", "| Arm | Metric | Median (bytes) | Median (MiB) | Ratio (numerator / denominator) |", "|---|---|---:|---:|---:|"]
    for arm in ARMS:
        for metric in RSS_FIELDS:
            value = median(records, outputs, arm, metric)
            lines.append(f"| {arm} | `{metric}` | {value:.1f} | {value / (1024**2):.4f} | — |")
        huge, peak = median(records, outputs, arm, "anon_huge_peak"), median(records, outputs, arm, "peak_rss")
        pct = ratio(huge, peak, arm + " anon_huge_peak/peak_rss")
        lines.append(f"| {arm} | `anon_huge_peak / peak_rss` (ratio) | numerator {huge:.1f} bytes | denominator {peak:.1f} bytes | {pct:.2f}% ({huge:.1f}/{peak:.1f} bytes) |")
    lines += ["", "### Replacement-phase shares (aggregated over 10 repetitions per arm)", "", "Replacement numerator sums the five registered intervals `replacement_1000` through `replacement_5000` over all 10 repetitions. Denominator sums the same counter over all eight registered phase intervals and all 10 repetitions. Faults means `minflt + majflt`; system time is `stime_us`. These phase-boundary sums are distinct from whole-process judge `faults` and `kernel_ms` medians.", "", "| Arm | Measure | Numerator | Denominator | Share |", "|---|---|---:|---:|---:|"]
    for arm in ARMS:
        for metric, label, unit in (("faults", "Fault counts (minflt + majflt)", "faults"), ("stime_us", "System CPU", "µs")):
            num, den = replacement_totals(records, arm, metric)
            pct = ratio(num, den, arm + " replacement " + metric)
            lines.append(f"| {arm} | {label} | {num} {unit} | {den} {unit} | {pct:.2f}% ({num}/{den} {unit}) |")
    sefer_sys = median(records, outputs, "sefer", "kernel_ms")
    mi_sys = median(records, outputs, "mi", "kernel_ms")
    sefer_user = median(records, outputs, "sefer", "user_ms")
    mi_user = median(records, outputs, "mi", "user_ms")
    sefer_faults = median(records, outputs, "sefer", "faults")
    mi_faults = median(records, outputs, "mi", "faults")
    user_gap = sefer_user - mi_user
    faults_gap = sefer_faults - mi_faults
    need(all(math.isfinite(value) for value in (sefer_user, mi_user, sefer_faults, mi_faults, user_gap, faults_gap)), "invalid whole-judge user/fault comparison")
    lines += ["", "| Comparison | Sefer median | mi median | Difference |", "|---|---:|---:|---:|"]
    lines.append(f"| Corrected judge wall time | {sefer_wall:.4f} ns/op | {mi_wall:.4f} ns/op | {sefer_wall-mi_wall:.4f} ns/op (numerator {sefer_wall-mi_wall:.4f} ns/op; denominator mi {mi_wall:.4f} ns/op; ratio {wall_ratio:.2f}%) |")
    lines.append(f"| Judge `user_ms` | {sefer_user:.1f} ms | {mi_user:.1f} ms | {user_gap:.1f} ms |")
    lines.append(f"| Judge `kernel_ms` | {sefer_sys:.1f} ms | {mi_sys:.1f} ms | {sefer_sys-mi_sys:.1f} ms |")
    lines.append(f"| Judge `faults` | {sefer_faults:.1f} faults | {mi_faults:.1f} faults | {faults_gap:.1f} faults |")
    lines.append(f"| System-time difference / corrected wall-time gap | numerator {system_gap_us:.1f} µs | denominator {wall_gap_us:.1f} µs | {share:.2f}% ({system_gap_us:.1f}/{wall_gap_us:.1f} µs) |")
    lines += ["", "The system-time share is a descriptive cross-counter comparison, not a causal decomposition: `getrusage` system time is whole-process and 10-ms-granular in the judge's output, while corrected wall time excludes sampler cost; numerator and denominator therefore have distinct measurement boundaries.", END]
    block = "\n".join(lines) + "\n"
    return csv_text, block

def update_report(block, check):
    old = REPORT.read_text(encoding="utf-8")
    need(old.count(START) == 1 and old.count(END) == 1, "generated Markdown delimiters missing or repeated")
    prefix = old[:old.index(START)]
    suffix = old[old.index(END) + len(END):]
    fresh = prefix + block.rstrip("\n") + suffix
    if check:
        need(CSV_PATH.read_text(encoding="utf-8") == csv_text_current, "summary CSV differs; regenerate")
        need(old == fresh, "generated Markdown differs; regenerate")
    else:
        CSV_PATH.write_text(csv_text_current, encoding="utf-8", newline="")
        REPORT.write_text(fresh, encoding="utf-8", newline="")

def selftest():
    ten = [{"arm": "a", "phase": {"intervals": [{"delta": {"minflt": value}}]}} for value in (2, 4) * 5]
    need(median(ten, {}, "a", "minflt", 0) == 3, "median selftest")
    records, outputs = [], {}
    for arm in ARMS:
        for rep in range(1, 11):
            intervals = [{"delta": {field: 0 for field in FIELDS}} for _ in PHASES]
            phase_payload = {"scope": "whole_process_timer_window", "range_attribution": "not_collected", "intervals": intervals}
            records.append({"arm": arm, "rep": rep, "scenario": "large_dense", "scale": 1, "exit_status": 0, "ops": 10374,
                            "phase": phase_payload})
            outputs[(arm, rep)] = {"arm": arm, "scenario": "large_dense", "ops": 10374,
                                   "p455_phase_accounting": phase_payload,
                                   "ns_per_op": 1, "ns_per_op_raw": 1, "user_ms": 0, "kernel_ms": 0, "faults": 0,
                                   **{field: 1 for field in RSS_FIELDS}}
    for record in records:
        for index, interval in enumerate(record["phase"]["intervals"]):
            interval["delta"]["minflt"] = 1
            interval["delta"]["stime_us"] = 1
    need(replacement_totals(records, "sefer", "faults") == (50, 80), "replacement fault aggregate selftest")
    need(replacement_totals(records, "sefer", "stime_us") == (50, 80), "replacement system aggregate selftest")
    need(ratio(10, 16, "replacement selftest") == 62.5, "share formula selftest")
    try:
        ratio(1, 0, "zero denominator selftest")
    except Invalid:
        pass
    else:
        raise Invalid("zero-denominator selftest was not rejected")
    records[0]["phase"]["intervals"][0]["delta"]["minflt"] = -1
    try:
        validate(records, outputs)
    except Invalid:
        print("selftest: OK (median, share aggregation/formula, zero-denominator and negative-counter rejection)")
        return
    raise Invalid("invalid-data selftest was not rejected")

def main(argv):
    if argv == ["--selftest"]:
        selftest(); return
    if argv not in ([], ["--check"]):
        raise Invalid("usage: p463_results_digest.py [--check|--selftest]")
    records, outputs = read_archive()
    csv_text, block = render(records, outputs)
    global csv_text_current
    csv_text_current = csv_text
    update_report(block, argv == ["--check"])
    print("check: OK" if argv == ["--check"] else "generated: P463_RESULTS_summary.csv and P463_RESULTS.md")

if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (Invalid, OSError, tarfile.TarError, json.JSONDecodeError) as exc:
        print("error: " + str(exc), file=sys.stderr)
        sys.exit(1)
