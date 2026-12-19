import argparse
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

SCENARIOS = (8, 9, 16)
EXPECTED_KEYS = {
    "schema", "cycle", "position", "regions", "elapsed_ns", "pair_count",
    "expected_recovery_count", "expected_recovery_share", "identity_probe_count",
    "identity_probe_matches", "claims_before", "claims_after",
}
MIN_CYCLES = 12

# Owner decision 2026-12-19: the P451 budget threshold is configurable with a
# default of 50 ns per pair. This is NOT a measured quantity: it was proposed by
# the parent round and accepted as the default before any P451 measurement
# exists, precisely so that the threshold stays preregistered. Any dispatch can
# override it via the workflow input; an explicit CLI flag overrides it locally.
DEFAULT_MAX_EXTRA_NS_PER_PAIR = 50.0


class Invalid(ValueError):
    pass


def reject_constant(value):
    raise Invalid("non-standard JSON numeric constant: " + value)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid("duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_line(line, source, line_number):
    try:
        row = json.loads(line, parse_constant=reject_constant, object_pairs_hook=unique_object)
    except (json.JSONDecodeError, Invalid) as error:
        raise Invalid(f"{source}:{line_number}: {error}") from error
    if type(row) is not dict or set(row) != EXPECTED_KEYS:
        raise Invalid(f"{source}:{line_number}: schema keys do not match exactly")
    if type(row["schema"]) is not str or row["schema"] != "p451.sample.v1":
        raise Invalid(f"{source}:{line_number}: unsupported schema")
    integer_keys = (
        "cycle", "position", "regions", "elapsed_ns", "pair_count",
        "expected_recovery_count", "identity_probe_count", "identity_probe_matches",
        "claims_before", "claims_after",
    )
    for key in integer_keys:
        if type(row[key]) is not int or row[key] < 0:
            raise Invalid(f"{source}:{line_number}: {key} must be a nonnegative integer")
    share = row["expected_recovery_share"]
    if type(share) not in (int, float) or not math.isfinite(share) or not 0 <= share <= 1:
        raise Invalid(f"{source}:{line_number}: invalid expected_recovery_share")
    regions = row["regions"]
    if regions not in SCENARIOS:
        raise Invalid(f"{source}:{line_number}: unexpected regions value")
    expected_count = 0 if regions == 8 else regions * 8
    if row["pair_count"] != 2304 or row["expected_recovery_count"] != expected_count:
        raise Invalid(f"{source}:{line_number}: pair count or recovery oracle mismatch")
    if not math.isclose(share, expected_count / 2304, rel_tol=0.0, abs_tol=1e-15):
        raise Invalid(f"{source}:{line_number}: recovery share oracle mismatch")
    expected_probes = 0 if regions == 8 else regions * 8
    if row["identity_probe_count"] != expected_probes or row["identity_probe_matches"] != expected_probes:
        raise Invalid(f"{source}:{line_number}: missing or failed identity probes")
    if row["claims_before"] != regions or row["claims_after"] != regions:
        raise Invalid(f"{source}:{line_number}: held-claim oracle mismatch")
    return row


def read_file(path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise Invalid(f"{path}: {error}") from error
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            raise Invalid(f"{path}:{number}: blank lines are not allowed")
        rows.append(parse_line(line, path, number))
    return rows


def read_sources(paths):
    if len(paths) == 1 and paths[0].is_dir():
        paths = [paths[0] / f"regions-{scenario}.jsonl" for scenario in SCENARIOS]
    if len(paths) == 1:
        return read_file(paths[0])
    expected_names = {f"regions-{scenario}.jsonl" for scenario in SCENARIOS}
    if len(paths) != 3 or {path.name for path in paths} != expected_names:
        raise Invalid("provide one mixed JSONL file or exactly regions-8, regions-9, regions-16")
    by_position = {}
    for path in paths:
        expected_region = int(path.stem.removeprefix("regions-"))
        file_rows = read_file(path)
        positions = [row["position"] for row in file_rows]
        if len(positions) != len(set(positions)) or any(a > b for a, b in zip(positions, positions[1:])):
            raise Invalid(f"{path}: rows are reordered or duplicated")
        if any(row["regions"] != expected_region for row in file_rows):
            raise Invalid(f"{path}: wrong scenario label")
        for row in file_rows:
            if row["position"] in by_position:
                raise Invalid("duplicate global sample position")
            by_position[row["position"]] = row
    if not by_position:
        return []
    max_position = max(by_position)
    present = set(by_position)
    missing = set(range(max_position + 1)) - present
    if missing:
        max_cycle = max(row["cycle"] for row in by_position.values())
        last_cycle_start = max_cycle * 3
        if any(position not in range(last_cycle_start, last_cycle_start + 3) for position in missing):
            raise Invalid("interior sample-position hole")
    return [by_position[position] for position in sorted(present)]


def validate_order(rows):
    previous_position = -1
    for row in rows:
        position = row["position"]
        expected_cycle, offset = divmod(position, 3)
        expected_regions = SCENARIOS[(expected_cycle + offset) % 3]
        if position <= previous_position or row["cycle"] != expected_cycle or row["regions"] != expected_regions:
            raise Invalid("scenario rotation/order or cycle labels mismatch")
        previous_position = position
    if not rows:
        return False
    max_position = rows[-1]["position"]
    present = {row["position"] for row in rows}
    max_cycle = max_position // 3
    if any(position not in range(max_cycle * 3, max_cycle * 3 + 3)
           for position in set(range(max_position + 1)) - present):
        raise Invalid("interior sample-position hole")
    if len(rows) < MIN_CYCLES * 3 or len(rows) % 3 != 0:
        return False
    by_cycle = {}
    for row in rows:
        by_cycle.setdefault(row["cycle"], set()).add(row["regions"])
    if any(len(group) != 3 for group in by_cycle.values()):
        return False
    return True


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def reduce(paths, budget):
    rows = read_sources(paths)
    if not rows:
        return "INSUFFICIENT", {"status": "INSUFFICIENT", "reason": "no samples"}
    complete = validate_order(rows)
    if not complete:
        return "INSUFFICIENT", {"status": "INSUFFICIENT", "complete_cycles": len(rows) // 3}
    by_cycle = {}
    for start in range(0, len(rows), 3):
        cycle_rows = rows[start:start + 3]
        cycle = cycle_rows[0]["cycle"]
        by_cycle[cycle] = {row["regions"]: row for row in cycle_rows}
    if any(set(group) != set(SCENARIOS) for group in by_cycle.values()):
        raise Invalid("cycle missing a scenario")
    deltas = {9: [], 16: []}
    for cycle in sorted(by_cycle):
        base_ns = by_cycle[cycle][8]["elapsed_ns"] / 2304
        for scenario in (9, 16):
            deltas[scenario].append(by_cycle[cycle][scenario]["elapsed_ns"] / 2304 - base_ns)
    medians = {scenario: median(values) for scenario, values in deltas.items()}
    decision = "linear_scan_acceptable_for_these_workloads" if all(value <= budget for value in medians.values()) else "indexing_warranted_for_evaluation"
    result = {
        "status": "VALID", "max_extra_ns_per_pair": budget,
        "complete_cycles": len(by_cycle),
        "paired_deltas_ns_per_pair": {str(k): v for k, v in deltas.items()},
        "median_delta_ns_per_pair": {str(k): v for k, v in medians.items()},
        "decision": decision,
        "scenarios": {
            str(scenario): {
                "samples": sum(row["regions"] == scenario for row in rows),
                "elapsed_ns": [row["elapsed_ns"] for row in rows if row["regions"] == scenario],
                "pair_count": 2304,
                "ns_per_pair": [row["elapsed_ns"] / 2304 for row in rows if row["regions"] == scenario],
                "expected_recovery_count": next(row["expected_recovery_count"] for row in rows if row["regions"] == scenario),
                "expected_recovery_share": next(row["expected_recovery_share"] for row in rows if row["regions"] == scenario),
            } for scenario in SCENARIOS
        },
    }
    return "VALID", result


def fixture(position):
    cycle, offset = divmod(position, 3)
    regions = SCENARIOS[(cycle + offset) % 3]
    count = 0 if regions == 8 else regions * 8
    probes = count
    return {
        "schema": "p451.sample.v1", "cycle": cycle, "position": position, "regions": regions,
        "elapsed_ns": 1000 + cycle + regions, "pair_count": 2304,
        "expected_recovery_count": count, "expected_recovery_share": count / 2304,
        "identity_probe_count": probes, "identity_probe_matches": probes,
        "claims_before": regions, "claims_after": regions,
    }


def selftest():
    rows = [fixture(position) for position in range(MIN_CYCLES * 3)]
    # Per-cycle extras differ, so the median of paired deltas (4.5 / 8.0) differs from the
    # difference of per-region medians (4.0 / 7.0): the fixture tells the two estimators apart.
    extras = {
        8: [0] * MIN_CYCLES,
        9: [3, 5, 4, 8, 4, 6, 2, 9, 4, 5, 7, 4],
        16: [10, 6, 8, 12, 7, 9, 5, 11, 8, 6, 14, 8],
    }
    if MIN_CYCLES != 12:
        raise AssertionError("selftest extras are written for 12 cycles")
    for row in rows:
        base = 100_000 + row["cycle"] * 100
        extra_per_pair = extras[row["regions"]][row["cycle"]]
        row["elapsed_ns"] = (base + extra_per_pair) * 2304
    encoded = [json.dumps(row, allow_nan=False) for row in rows]
    status, _ = reduce_text_fixture(encoded)
    if status != "VALID":
        raise AssertionError("synthetic valid fixture rejected")
    if reduce_text_fixture(encoded[:-1])[0] != "INSUFFICIENT":
        raise AssertionError("truncated series was not insufficient")
    reordered = encoded.copy()
    reordered[0], reordered[1] = reordered[1], reordered[0]
    if reduce_text_fixture(reordered)[0] != "INVALID":
        raise AssertionError("reordered scenarios were not invalid")
    for constant in ("NaN", "Infinity", "-Infinity"):
        bad = encoded.copy()
        row_text = bad[0]
        bad[0] = re.sub(r'"expected_recovery_share": [^,}]+', '"expected_recovery_share": ' + constant, row_text)
        if reduce_text_fixture(bad)[0] != "INVALID":
            raise AssertionError(constant + " was not invalid")
    missing = dict(rows[0])
    del missing["expected_recovery_count"]
    if reduce_text_fixture([json.dumps(missing)] + encoded[1:])[0] != "INVALID":
        raise AssertionError("missing oracle was not invalid")
    duplicate = encoded[0][:-1] + ',"cycle":0}'
    if reduce_text_fixture([duplicate] + encoded[1:])[0] != "INVALID":
        raise AssertionError("duplicate key was not invalid")
    with tempfile.TemporaryDirectory() as temp:
        root = pathlib.Path(temp)
        script = pathlib.Path(__file__).resolve()
        for scenario in SCENARIOS:
            selected = [row for row in rows if row["regions"] == scenario]
            (root / f"regions-{scenario}.jsonl").write_text(
                "".join(json.dumps(row, allow_nan=False) + "\n" for row in selected), encoding="utf-8")
        args = [sys.executable, "-B", "-I", str(script)]
        region_paths = [str(root / f"regions-{scenario}.jsonl") for scenario in SCENARIOS]
        expected_budget = {
            "1e3": True, "+5": True, "05": True, "5": True, ".5": True,
            "": False, "0": False, "-1": False, "NaN": False, "Infinity": False,
            "-Infinity": False, "1e9999": False, "abc": False,
        }
        for value, expected in expected_budget.items():
            try:
                parse_budget(value)
                function_accepts = True
            except argparse.ArgumentTypeError:
                function_accepts = False
            preflight = subprocess.run(args + ["--validate-budget", value], capture_output=True, text=True)
            reduction = subprocess.run(
                args + ["--max-extra-ns-per-pair", value] + region_paths, capture_output=True, text=True)
            if {function_accepts, preflight.returncode == 0, reduction.returncode == 0} != {expected}:
                raise AssertionError(f"budget {value!r}: function/preflight/reduction stages disagree or differ from {expected}")
        cli = subprocess.run(
            args + ["--max-extra-ns-per-pair", "6", str(root / "regions-8.jsonl"),
                    str(root / "regions-9.jsonl"), str(root / "regions-16.jsonl")],
            capture_output=True, text=True)
        if cli.returncode != 0:
            raise AssertionError(f"complete per-region CLI failed: {cli.stderr}")
        result = json.loads(cli.stdout)
        if result["status"] != "VALID" or result["complete_cycles"] != MIN_CYCLES:
            raise AssertionError("complete per-region CLI result was not valid")
        if result["paired_deltas_ns_per_pair"] != {"9": [float(x) for x in extras[9]], "16": [float(x) for x in extras[16]]}:
            raise AssertionError("per-cycle paired deltas differ from synthetic expectations")
        if result["median_delta_ns_per_pair"] != {"9": 4.5, "16": 8.0}:
            raise AssertionError("median of paired deltas differs from synthetic expectations")
        if result["decision"] != "indexing_warranted_for_evaluation":
            raise AssertionError("synthetic budget decision mismatch")
        if result["max_extra_ns_per_pair"] != 6.0 or result["max_extra_ns_per_pair_source"] != "override":
            raise AssertionError("explicit budget value or source mismatch")
        no_flag = subprocess.run(args + region_paths, capture_output=True, text=True)
        if no_flag.returncode != 0:
            raise AssertionError(f"default-budget reduction failed: {no_flag.stderr}")
        default_result = json.loads(no_flag.stdout)
        if default_result["max_extra_ns_per_pair"] != DEFAULT_MAX_EXTRA_NS_PER_PAIR:
            raise AssertionError("default budget value mismatch")
        if default_result["max_extra_ns_per_pair_source"] != "default":
            raise AssertionError("omitted flag was not reported as source=default")
        explicit_default = subprocess.run(
            args + ["--max-extra-ns-per-pair", str(int(DEFAULT_MAX_EXTRA_NS_PER_PAIR))] + region_paths,
            capture_output=True, text=True)
        if explicit_default.returncode != 0 or json.loads(explicit_default.stdout)["max_extra_ns_per_pair_source"] != "override":
            raise AssertionError("explicit default-valued flag was not reported as source=override")
        default_validate = subprocess.run(
            args + ["--validate-budget", str(int(DEFAULT_MAX_EXTRA_NS_PER_PAIR))],
            capture_output=True, text=True)
        if default_validate.returncode != 0:
            raise AssertionError(f"default budget failed --validate-budget: {default_validate.stderr}")
        mixed = root / "mixed.jsonl"
        mixed.write_text("\n".join(encoded[:-1]) + "\n", encoding="utf-8")
        truncated = subprocess.run(args + ["--max-extra-ns-per-pair", "1", str(mixed)], capture_output=True, text=True)
        if truncated.returncode == 0 or json.loads(truncated.stdout)["status"] != "INSUFFICIENT":
            raise AssertionError("CLI did not fail nonzero for truncated series")
        malformed = root / "malformed.jsonl"
        malformed.write_text("not json\n", encoding="utf-8")
        invalid = subprocess.run(args + ["--max-extra-ns-per-pair", "1", str(malformed)], capture_output=True, text=True)
        if invalid.returncode == 0 or json.loads(invalid.stdout)["status"] != "INVALID":
            raise AssertionError("CLI did not fail nonzero for malformed input")
        short = root / "regions-9.jsonl"
        short.write_text("\n".join(json.dumps(row) for row in [r for r in rows if r["regions"] == 9][:-1]), encoding="utf-8")
        status, _ = reduce_text_fixture_files(root)
        if status != "INSUFFICIENT":
            raise AssertionError("truncated per-scenario tail was not insufficient")
        for scenario in SCENARIOS:
            selected = [row for row in rows if row["regions"] == scenario]
            if scenario == 8:
                selected = [row for row in selected if row["position"] != 34]
            (root / f"regions-{scenario}.jsonl").write_text("\n".join(json.dumps(row) for row in selected), encoding="utf-8")
        status, _ = reduce_text_fixture_files(root)
        if status != "INSUFFICIENT":
            raise AssertionError("final-cycle missing position 34 with later position 35 was not insufficient")
    print("P451 reducer selftest: PASS (12-cycle per-region CLI medians/decision, budget default and override sources, default passes --validate-budget, budget preflight parity incl. non-numeric rejection, truncation CLI exit, malformed CLI exit, NaN, Infinity, -Infinity, duplicate key, missing oracle, reordered labels, final-cycle hole with later position, per-file truncation)")


def reduce_text_fixture(lines):
    try:
        rows = [parse_line(line, "fixture", number) for number, line in enumerate(lines, 1)]
        complete = validate_order(rows)
    except Invalid:
        return "INVALID", {}
    return ("VALID", {}) if complete else ("INSUFFICIENT", {})


def reduce_text_fixture_files(root):
    try:
        paths = [root / f"regions-{scenario}.jsonl" for scenario in SCENARIOS]
        rows = read_sources(paths)
        complete = validate_order(rows)
    except Invalid:
        return "INVALID", {}
    return ("VALID", {}) if complete else ("INSUFFICIENT", {})


def parse_budget(value):
    from decimal import Decimal, InvalidOperation

    try:
        exact = Decimal(value)
    except (InvalidOperation, ValueError):
        raise argparse.ArgumentTypeError("budget must be a positive finite number") from None
    if not exact.is_finite() or exact <= 0:
        raise argparse.ArgumentTypeError("budget must be a positive finite number")
    result = float(exact)
    if not math.isfinite(result) or result <= 0:
        raise argparse.ArgumentTypeError("budget must be representable as a positive finite float")
    return result


def main():
    parser = argparse.ArgumentParser(description="Strict P451 JSONL reducer")
    parser.add_argument("paths", nargs="*", type=pathlib.Path)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument(
        "--max-extra-ns-per-pair", type=parse_budget, default=None,
        help="maximum allowed extra latency per insert/remove pair in ns "
             "over the 8-region baseline (positive finite number); "
             "defaults to %g" % DEFAULT_MAX_EXTRA_NS_PER_PAIR)
    parser.add_argument("--validate-budget", type=parse_budget, metavar="VALUE")
    parser.add_argument("--reduction-json", type=pathlib.Path)
    args = parser.parse_args()
    if args.validate_budget is not None:
        if args.paths or args.max_extra_ns_per_pair is not None:
            parser.error("--validate-budget cannot be combined with reducer inputs")
        return 0
    if args.reduction_json:
        try:
            result = json.loads(args.reduction_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            parser.error(str(error))
        if result.get("status") != "VALID":
            parser.error("reduction JSON must contain a VALID result")
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    if args.selftest:
        selftest()
        return 0
    if args.max_extra_ns_per_pair is None:
        budget = DEFAULT_MAX_EXTRA_NS_PER_PAIR
        budget_source = "default"
    else:
        budget = args.max_extra_ns_per_pair
        budget_source = "override"
    if not args.paths:
        parser.error("provide JSONL paths or --selftest")
    try:
        status, result = reduce(args.paths, budget)
    except Invalid as error:
        print(json.dumps({"status": "INVALID", "reason": str(error)}, sort_keys=True, allow_nan=False))
        return 2
    result["max_extra_ns_per_pair"] = budget
    result["max_extra_ns_per_pair_source"] = budget_source
    result["status"] = status
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if status == "VALID" else 2


if __name__ == "__main__":
    sys.exit(main())
