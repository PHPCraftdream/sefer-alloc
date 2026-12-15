#!/usr/bin/env python3
"""Fail-closed paired P435 reducer for the existing g1_wild_judge schema."""
import argparse
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path

SCENARIOS = ("growmix", "grow64", "regrow", "wild", "phase", "grow1k", "large")
REPS = tuple(range(1, 13))
ARMS = ("off", "on", "mi")
ORDERS = (("off", "on", "mi"), ("off", "mi", "on"),
          ("on", "off", "mi"), ("on", "mi", "off"),
          ("mi", "off", "on"), ("mi", "on", "off"))


class Invalid(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid("duplicate JSON key: " + key)
        result[key] = value
    return result


def strict_json(text):
    return json.loads(text, object_pairs_hook=_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(Invalid("non-finite JSON constant: " + value)))


def exact_uint(row, key):
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise Invalid("%s must be a nonnegative exact integer" % key)
    return value


def finite_positive(row, key):
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise Invalid("%s must be finite and positive" % key)
    return float(value)


def validate(records, scenario, journal):
    expected = {(rep, arm) for rep in REPS for arm in ARMS}
    seen = {}
    for row in records:
        if not isinstance(row, dict) or row.get("scenario") != scenario:
            raise Invalid("wrong scenario or malformed record")
        arm, rep = row.get("slot_arm"), row.get("rep")
        if arm not in ARMS or isinstance(rep, bool) or not isinstance(rep, int):
            raise Invalid("invalid slot arm/rep")
        expected_root_arm = "mi" if arm == "mi" else "sefer"
        expected_feature = arm == "on"
        if row.get("arm") != expected_root_arm:
            raise Invalid("judge arm does not match slot arm")
        if type(row.get("p435_bank_first")) is not bool or row["p435_bank_first"] is not expected_feature:
            raise Invalid("root p435_bank_first feature identity mismatch")
        key = (rep, arm)
        if key in seen:
            raise Invalid("duplicate arm/rep")
        seen[key] = row
        for metric in ("seed", "ops", "checksum", "peak_rss", "bank_find_calls", "bank_find_hits", "bank_chance"):
            exact_uint(row, metric)
        finite_positive(row, "ns_per_op")
        attempts = exact_uint(row, "bank_chance")
        calls = row["bank_find_calls"]
        hits = row["bank_find_hits"]
        if attempts > calls or hits > calls:
            raise Invalid("bank probe attempts/hits exceed total bank calls")
        lower_bound = max(0, hits - (calls - attempts))
        row["bank_first_hit_lower_bound"] = lower_bound
        row["bank_first_hit_lower_bound_fraction"] = (lower_bound / attempts) if attempts else None
        if arm == "on" and (attempts == 0 or lower_bound == 0):
            raise Invalid("zero ON bank attempts or conservative bank-first hit lower bound")
        if arm != "on" and row["p435_bank_first"]:
            raise Invalid("OFF/reference arm unexpectedly has feature enabled")
        if "p496_route" in row and row["p496_route"] is not None:
            route = row["p496_route"]
            if not isinstance(route, dict) or row.get("p496_diagnostic_only") is not True:
                raise Invalid("P496 population requires route object and diagnostic marker")
            counts = [exact_uint(route, key) for key in ("own_only", "bank_only", "both", "neither")]
            misses = exact_uint(route, "memo_misses")
            if sum(counts) != misses:
                raise Invalid("P496 four outcomes must sum to memo_misses")
    if set(seen) != expected:
        raise Invalid("truncated/incomplete scenario/rep/arm matrix")
    expected_journal = []
    for rep in REPS:
        expected_journal.append((rep, ORDERS[(rep - 1) % len(ORDERS)]))
        rows = [seen[(rep, arm)] for arm in ARMS]
        for metric in ("seed", "checksum", "ops"):
            if len({row[metric] for row in rows}) != 1:
                raise Invalid("paired workload mismatch: %s" % metric)
    if journal != expected_journal:
        raise Invalid("incomplete, duplicate, or permuted order journal")
    return seen


def t_critical_975(df):
    # Two-sided 95% Student-t critical values (df 1..30); all evaluations use df=11.
    table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
             7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
             13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
             18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074,
             23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052,
             28: 2.048, 29: 2.045, 30: 2.042}
    if df not in table:
        raise Invalid("unsupported paired interval degrees of freedom")
    return table[df]


def paired_ci(seen, scenario, numerator, denominator):
    logs = [math.log(finite_positive(seen[(r, numerator)], "ns_per_op") /
                     finite_positive(seen[(r, denominator)], "ns_per_op")) for r in REPS]
    mean = statistics.mean(logs)
    se = statistics.stdev(logs) / math.sqrt(len(logs))
    critical = t_critical_975(len(logs) - 1)
    return {"geomean": math.exp(mean), "lower": math.exp(mean - critical * se),
            "upper": math.exp(mean + critical * se)}


def evaluate(records, scenario, journal):
    seen = validate(records, scenario, journal)
    on_off = paired_ci(seen, scenario, "on", "off")
    mi = paired_ci(seen, scenario, "on", "mi") if scenario == "growmix" else None
    off_rss = statistics.median(seen[(r, "off")]["peak_rss"] for r in REPS)
    on_rss = statistics.median(seen[(r, "on")]["peak_rss"] for r in REPS)
    # Median of even sample may be fractional; exact integer comparison is
    # equivalent to comparing sums of the two middle RSS observations.
    off_sorted = sorted(seen[(r, "off")]["peak_rss"] for r in REPS)
    on_sorted = sorted(seen[(r, "on")]["peak_rss"] for r in REPS)
    off_twice, on_twice = off_sorted[5] + off_sorted[6], on_sorted[5] + on_sorted[6]
    memory_stop = on_twice * 10 > off_twice * 11 and on_twice - off_twice > 2 * 64 * 1024 * 1024
    limits_ok = (on_off["upper"] < 1.0 and mi["upper"] <= 1.10) if scenario == "growmix" else (on_off["upper"] <= 1.05)
    decision = "GO" if limits_ok and not memory_stop else "NO-GO"
    on_rows = [seen[(r, "on")] for r in REPS]
    on_attempts = sum(row["bank_chance"] for row in on_rows)
    on_route_hit_lower_bound = sum(row["bank_first_hit_lower_bound"] for row in on_rows)
    activation_lower_bound_fraction = on_route_hit_lower_bound / on_attempts
    return {"scenario": scenario, "pairs": len(REPS), "on_off_paired_95ci": on_off,
            "growmix_on_mi_paired_95ci": mi, "off_median_peak_rss_bytes": off_rss,
            "on_median_peak_rss_bytes": on_rss, "memory_stop": memory_stop,
            "on_bank_probe_attempts": on_attempts,
            "on_bank_first_hit_lower_bound": on_route_hit_lower_bound,
            "on_bank_first_hit_lower_bound_fraction": activation_lower_bound_fraction,
            "decision": decision}


HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def validate_provenance(directory):
    d = Path(directory)

    def text(name):
        path = d / name
        if not path.is_file():
            raise Invalid("missing provenance file: " + name)
        return path.read_text(encoding="utf-8").strip()

    commit, tree = text("source-commit-sha.txt"), text("source-tree-sha.txt")
    if not HEX40.fullmatch(commit) or not HEX40.fullmatch(tree):
        raise Invalid("invalid source commit or tree SHA")
    if text("source-status.txt"):
        raise Invalid("source tree was not clean at checkout")
    shas = []
    for name in ("binary-off.sha256", "binary-on.sha256"):
        words = text(name).split()
        if not words or not HEX64.fullmatch(words[0]):
            raise Invalid("invalid binary SHA256 in " + name)
        shas.append(words[0])
    if shas[0] == shas[1]:
        raise Invalid("feature-off and feature-on binaries are identical")
    rustc, cargo, target = text("rustc-vv.txt"), text("cargo-version.txt"), text("target.txt")
    if "host:" not in rustc or not cargo or not target.startswith("target: "):
        raise Invalid("incomplete toolchain provenance")
    return {"source_commit_sha": commit, "source_tree_sha": tree,
            "binary_off_sha256": shas[0], "binary_on_sha256": shas[1],
            "target": target[len("target: "):]}


def aggregate(results):
    # Overall GO only if every registered scenario was reduced from one source
    # commit and every per-scenario verdict is GO (growmix target plus guards).
    by = {}
    for result in results:
        scenario = result.get("scenario") if isinstance(result, dict) else None
        if (scenario not in SCENARIOS or scenario in by
                or result.get("decision") not in ("GO", "NO-GO")
                or not isinstance(result.get("provenance"), dict)):
            raise Invalid("unknown, duplicate or malformed per-scenario reduction")
        by[scenario] = result
    missing = sorted(set(SCENARIOS) - set(by))
    if missing:
        raise Invalid("overall verdict needs every registered scenario; missing: " + ",".join(missing))
    identities = {(r["provenance"].get("source_commit_sha"), r["provenance"].get("source_tree_sha"))
                  for r in by.values()}
    if len(identities) != 1:
        raise Invalid("scenarios were reduced from different source commits")
    decisions = {s: by[s]["decision"] for s in SCENARIOS}
    overall = "GO" if all(v == "GO" for v in decisions.values()) else "NO-GO"
    return {"overall": overall, "per_scenario": decisions,
            "source_commit_sha": next(iter(identities))[0]}


def judge_record(stdout, scenario, slot_arm, rep, seed):
    flag_lines = [line for line in stdout.splitlines()
                  if line.startswith("RESULT p435_bank_first=")]
    if len(flag_lines) != 1:
        raise Invalid("expected exactly one RESULT p435_bank_first line")
    literal = flag_lines[0][len("RESULT p435_bank_first="):]
    if literal == "true":
        feature = True
    elif literal == "false":
        feature = False
    else:
        raise Invalid("invalid RESULT p435_bank_first value: " + literal)
    objects = [line for line in stdout.splitlines()
               if line.lstrip().startswith("{") and line.rstrip().endswith("}")]
    if len(objects) != 1:
        raise Invalid("expected exactly one judge JSON object line")
    row = strict_json(objects[0])
    expected_root_arm = "mi" if slot_arm == "mi" else "sefer"
    if (not isinstance(row, dict) or row.get("scenario") != scenario
            or row.get("seed") != seed or row.get("arm") != expected_root_arm):
        raise Invalid("judge JSON scenario/seed/arm identity mismatch")
    row["p435_bank_first"] = feature
    row["slot_arm"], row["rep"] = slot_arm, rep
    return row


def read_records(directory):
    paths = sorted(Path(directory).glob("rec_*.json"))
    if not paths:
        raise Invalid("no records")
    records = []
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        objects = [line for line in lines if line.lstrip().startswith("{") and line.rstrip().endswith("}")]
        if len(objects) != 1:
            raise Invalid("expected exactly one judge JSON object line in " + path.name)
        row = strict_json(objects[0])
        name = path.stem.split("_")
        if len(name) != 4 or name[0] != "rec" or row.get("scenario") != name[1] or row.get("slot_arm") != name[2] or str(row.get("rep")) != name[3]:
            raise Invalid("record metadata does not match filename: " + path.name)
        records.append(row)
    journal = []
    for line in (Path(directory) / "order.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 4:
            raise Invalid("malformed order journal")
        try:
            journal.append((int(parts[0]), tuple(parts[1:])))
        except ValueError as exc:
            raise Invalid("malformed order journal") from exc
    return records, journal


def selftest():
    rows, journal = [], []
    for rep in REPS:
        order = ORDERS[(rep - 1) % len(ORDERS)]
        journal.append((rep, order))
        for arm in ARMS:
            rows.append({"scenario": "growmix", "arm": "mi" if arm == "mi" else "sefer",
                         "slot_arm": arm, "rep": rep, "p435_bank_first": arm == "on",
                         "seed": 2000 + rep, "ops": 1000, "checksum": rep,
                         "ns_per_op": 9.0 if arm == "on" else 10.0, "peak_rss": 1000000,
                         "bank_chance": 2 if arm == "on" else 0,
                         "bank_find_calls": 3 if arm == "on" else 1,
                         "bank_find_hits": 2 if arm == "on" else 1})
    assert evaluate(rows, "growmix", journal)["decision"] == "GO"
    cases = [
        ("truncated", rows[:-1], journal),
        ("nan", [dict(r, ns_per_op=float("nan")) if r["arm"] == "sefer" and r["rep"] == 1 else r for r in rows], journal),
        ("infinity", [dict(r, ns_per_op=float("inf")) if r["arm"] == "sefer" and r["rep"] == 1 else r for r in rows], journal),
        ("swapped-arm-order", [dict(r, slot_arm={"off": "on", "on": "off", "mi": "mi"}[r["slot_arm"]]) for r in rows], journal),
        ("zero-activation", [dict(r, bank_chance=0, bank_find_calls=0, bank_find_hits=0) if r["slot_arm"] == "on" else r for r in rows], journal),
        ("feature-metadata-mismatch", [dict(r, p435_bank_first=False) if r["slot_arm"] == "on" else r for r in rows], journal),
        ("judge-arm-mismatch", [dict(r, arm="mi") if r["slot_arm"] == "on" else r for r in rows], journal),
        ("permuted-journal", rows, [(r, tuple(reversed(order))) for r, order in journal]),
        ("swapped-binary-feature-identity", [dict(r, p435_bank_first=not r["p435_bank_first"]) if r["slot_arm"] == "on" else r for r in rows], journal),
    ]
    for label, candidate, cand_journal in cases:
        try:
            evaluate(candidate, "growmix", cand_journal)
        except Invalid:
            continue
        raise AssertionError("negative case accepted: " + label)

    treatment = next(r for r in rows if r["slot_arm"] == "on" and r["rep"] == 1)
    payload = {k: v for k, v in treatment.items()
               if k not in ("slot_arm", "rep", "p435_bank_first")}
    judge_json = json.dumps(payload, separators=(",", ":"))
    valid_stdout = ("RESULT elapsed_ns=1\nRESULT p435_bank_first=true\n"
                    + judge_json + "\n")
    parsed = judge_record(valid_stdout, "growmix", "on", 1, 2001)
    assert parsed["p435_bank_first"] is True
    assert parsed["slot_arm"] == "on" and parsed["rep"] == 1

    negative_stdouts = [
        ("missing-result", "RESULT elapsed_ns=1\n" + judge_json),
        ("duplicate-result", "RESULT p435_bank_first=true\nRESULT p435_bank_first=true\n" + judge_json),
        ("invalid-result", "RESULT p435_bank_first=True\n" + judge_json),
        ("duplicate-json", "RESULT p435_bank_first=true\n" + judge_json + "\n" + judge_json),
    ]
    for label, stdout in negative_stdouts:
        try:
            judge_record(stdout, "growmix", "on", 1, 2001)
        except Invalid:
            continue
        raise AssertionError("negative collector case accepted: " + label)

    swapped_stdout = ("RESULT elapsed_ns=1\nRESULT p435_bank_first=false\n"
                      + judge_json + "\n")
    swapped_row = judge_record(swapped_stdout, "growmix", "on", 1, 2001)
    assert swapped_row["p435_bank_first"] is False
    assert swapped_row["slot_arm"] == "on"
    swapped_rows = [swapped_row if r["slot_arm"] == "on" and r["rep"] == 1 else r
                    for r in rows]
    try:
        evaluate(swapped_rows, "growmix", journal)
    except Invalid:
        pass
    else:
        raise AssertionError("negative case accepted: swapped-binary-collector-control")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        files = {"source-commit-sha.txt": "a" * 40, "source-tree-sha.txt": "b" * 40,
                 "source-status.txt": "", "binary-off.sha256": "c" * 64 + "  off",
                 "binary-on.sha256": "d" * 64 + "  on",
                 "rustc-vv.txt": "rustc 1.0\nhost: x86_64-unknown-linux-gnu\n",
                 "cargo-version.txt": "cargo 1.0\n", "target.txt": "target: x86_64-unknown-linux-gnu\n"}

        def write(**over):
            for name, body in {**files, **over}.items():
                (d / name).write_text(body, encoding="utf-8")

        write()
        assert validate_provenance(d)["binary_on_sha256"] == "d" * 64
        for label, over in (("dirty-tree", {"source-status.txt": " M x\n"}),
                            ("equal-binaries", {"binary-on.sha256": "c" * 64 + "  on"}),
                            ("bad-commit", {"source-commit-sha.txt": "zz"}),
                            ("no-host", {"rustc-vv.txt": "rustc 1.0\n"})):
            write(**over)
            try:
                validate_provenance(d)
            except Invalid:
                continue
            raise AssertionError("provenance case accepted: " + label)
        write()
        (d / "binary-off.sha256").unlink()
        try:
            validate_provenance(d)
        except Invalid:
            pass
        else:
            raise AssertionError("missing provenance file accepted")
    prov = {"source_commit_sha": "a" * 40, "source_tree_sha": "b" * 40}

    def reduction(scenario, decision="GO", provenance=prov):
        return {"scenario": scenario, "decision": decision, "provenance": provenance}

    full = [reduction(s) for s in SCENARIOS]
    assert aggregate(full)["overall"] == "GO"
    assert aggregate([reduction(s, "NO-GO" if s == "wild" else "GO") for s in SCENARIOS])["overall"] == "NO-GO"
    for label, candidate in (
            ("missing-scenario", full[:-1]), ("duplicate-scenario", full + [full[0]]),
            ("mixed-commits", full[:-1] + [reduction("large", provenance=dict(prov, source_commit_sha="e" * 40))])):
        try:
            aggregate(candidate)
        except Invalid:
            continue
        raise AssertionError("aggregate case accepted: " + label)
    print("P435 selftest passed: synthetic valid paired data; 14 invalid evidence cases, provenance cases and overall-verdict cases rejected")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
        return 0
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("command", nargs="?")
    parser.add_argument("--records-dir")
    parser.add_argument("--scenario", choices=SCENARIOS)
    parser.add_argument("--reductions-dir")
    if len(sys.argv) == 1 or "-h" in sys.argv or "--help" in sys.argv:
        print("usage: p435_slot_tools.py --selftest | reduce --records-dir DIR --scenario SCENARIO | aggregate --reductions-dir DIR", file=sys.stderr)
        return 64
    try:
        args = parser.parse_args()
    except SystemExit:
        return 64
    if args.command == "aggregate" and args.reductions_dir is not None and args.records_dir is None and args.scenario is None:
        try:
            paths = sorted(Path(args.reductions_dir).glob("*/reduction.json"))
            verdict = aggregate([strict_json(p.read_text(encoding="utf-8")) for p in paths])
            print(json.dumps(verdict, sort_keys=True, allow_nan=False))
            return 0
        except (Invalid, OSError, json.JSONDecodeError) as exc:
            print("INVALID: %s" % exc, file=sys.stderr)
            return 2
    if args.command != "reduce" or args.records_dir is None or args.scenario is None:
        print("usage: p435_slot_tools.py --selftest | reduce --records-dir DIR --scenario SCENARIO | aggregate --reductions-dir DIR", file=sys.stderr)
        return 64
    try:
        provenance = validate_provenance(args.records_dir)
        records, journal = read_records(args.records_dir)
        result = evaluate(records, args.scenario, journal)
        result["provenance"] = provenance
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except (Invalid, OSError, json.JSONDecodeError) as exc:
        print("INVALID: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
