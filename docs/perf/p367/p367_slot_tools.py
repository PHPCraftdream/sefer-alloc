"""Strict P367 journal validator and paired reducer for Linux/x86_64 samples."""
from __future__ import annotations
import argparse
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "docs", "perf", "p427"))
from p427_slot_tools import paired_stats, tcrit_975
import p427_slot_tools as stats_module
stats_module.REPS = 30
stats_module.DF = 29

ARMS = ("default", "off", "always")
SIZES = (1_048_576, 67_108_864)
SAMPLES = tuple(range(1, 31))
FRESH_LOAD_OPS = 10_000
OPS = {1_048_576: 8, 67_108_864: 2}
COUNTERS = {"segments_reserved_delta", "large_cache_hits_delta"}
KEYS = {"schema", "run_id", "run_attempt", "sample", "scenario", "arm", "size_bytes", "path", "ops", "elapsed_ns", "ns_per_op", "checksum", "validation", "host", "configuration", "activation"}


def fail(message):
    raise ValueError(message)


def pairs_hook(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            fail("duplicate JSON key: " + key)
        out[key] = value
    return out


def reject_constant(value):
    fail("non-finite JSON constant: " + value)


def expected_cells():
    cells = []
    for size in SIZES:
        for path in ("fresh", "hit"):
            cells.extend(("alloc", size, path, arm) for arm in ARMS)
        cells.append(("alloc", size, "reference", "mimalloc"))
    cells.extend((scenario, 0, "public_api", arm) for scenario in ("setter", "getter") for arm in ARMS)
    cells.append(("tuple_getter", 0, "public_api", "default"))
    cells.extend(("fresh_load", 0, "published_always", arm) for arm in ("fresh_load", "control"))
    return cells


def expected_ops_checksum(scenario, size, path, arm):
    """Exact judge outputs; alloc checksum is sum((i+17)+i)=ops^2+16*ops."""
    if scenario == "alloc":
        ops = OPS[size]
        return ops, ops * ops + 16 * ops
    if scenario == "fresh_load":
        return FRESH_LOAD_OPS, FRESH_LOAD_OPS * 2  # version 1 + Always code 1
    if scenario in ("setter", "getter", "tuple_getter"):
        return 8, 8  # setter final version 8; getter bool matches; tuple getter bool matches
    fail("no expected ops/checksum for cell")


def invocation_order():
    cells = expected_cells()
    order = []
    for sample in SAMPLES:
        shift = (sample - 1) % len(cells)
        order.extend({"sample": sample, "scenario": s, "size_bytes": z, "path": p, "arm": a}
                     for s, z, p, a in cells[shift:] + cells[:shift])
    return order


def validate_record(text):
    r = json.loads(text, object_pairs_hook=pairs_hook, parse_constant=reject_constant)
    if type(r) is not dict or set(r) != KEYS:
        fail("record keys differ from exact schema")
    for key in ("schema", "sample", "size_bytes", "ops", "elapsed_ns", "checksum"):
        if type(r[key]) is not int or r[key] < 0:
            fail("invalid integer " + key)
    if r["schema"] != 1 or not 1 <= r["sample"] <= 30:
        fail("invalid schema/sample")
    for key in ("run_id", "run_attempt"):
        value = r[key]
        if type(value) is not str or not value or not value.isascii() or not all(c.isalnum() or c in "_-" for c in value):
            fail("invalid " + key)
    if type(r["host"]) is not dict or set(r["host"]) != {"os", "arch"}:
        fail("missing host identity")
    if r["host"] != {"os": "linux", "arch": "x86_64"}:
        fail("incompatible host; P367 requires Linux x86_64")
    for key in ("scenario", "arm", "path"):
        if type(r[key]) is not str:
            fail("invalid label " + key)
    if type(r["validation"]) is not bool or not r["validation"]:
        fail("validation false")
    if r["ops"] <= 0 or r["checksum"] == 0 or r["elapsed_ns"] <= 0:
        fail("zero ops/checksum or nonpositive elapsed_ns")
    npo = r["ns_per_op"]
    if type(npo) not in (int, float) or not math.isfinite(npo) or npo <= 0:
        fail("invalid ns_per_op")
    calc = r["elapsed_ns"] / r["ops"]
    if abs(npo - calc) > max(0.51, 0.005 * calc):
        fail("ns_per_op inconsistent with elapsed_ns/ops")
    conf, activation = r["configuration"], r["activation"]
    if type(conf) is not dict:
        fail("missing actual policy configuration")
    if type(activation) is not dict or set(activation) != COUNTERS:
        fail("activation exact shape required")
    scenario, arm, path, size = r["scenario"], r["arm"], r["path"], r["size_bytes"]
    if (scenario, size, path, arm) not in expected_cells():
        fail("cell is not in the exact registered matrix")
    expected_ops, expected_checksum = expected_ops_checksum(scenario, size, path, arm)
    if r["ops"] != expected_ops or r["checksum"] != expected_checksum:
        fail("ops/checksum differ from exact judge formula")
    if scenario == "alloc":
        if size not in SIZES or r["ops"] != OPS[size]:
            fail("allocation size/ops mismatch")
        if arm in ARMS:
            if path not in ("fresh", "hit"):
                fail("bad Sefer allocation path")
            mode, version = conf.get("mode"), conf.get("version")
            if type(version) is not int or version < 0:
                fail("invalid resolved policy version")
            if arm == "default" and (version != 0 or mode != "always"):
                fail("default label/resolved mode-version mismatch")
            if arm == "off" and (version < 1 or mode != "off"):
                fail("off label/resolved mode-version mismatch")
            if arm == "always" and (version < 1 or mode != "always"):
                fail("always label/resolved mode-version mismatch")
            if set(conf) != {"version", "mode", "published", "profile"} or type(conf["published"]) is not bool or conf["published"] != (version > 0) or conf["profile"] != "release":
                fail("Sefer configuration shape/value invalid")
            if any(type(activation[k]) is not int or activation[k] < 0 for k in COUNTERS):
                fail("Sefer activation counters required")
            reserved, hits = activation["segments_reserved_delta"], activation["large_cache_hits_delta"]
            if path == "fresh" and not (reserved > 0 and hits == 0):
                fail("fresh activation invalid")
            if path == "hit" and not (reserved == 0 and hits == r["ops"]):
                fail("hit activation invalid")
        elif arm == "mimalloc":
            if path != "reference" or conf != {"allocator": "mimalloc", "sefer_activation": False}:
                fail("mimalloc reference config invalid")
        else:
            fail("unknown allocation arm")
    elif scenario in ("setter", "getter"):
        if arm not in ARMS or size != 0 or path != "public_api" or r["ops"] != 8:
            fail("public API cell invalid")
        mode, version = conf.get("mode"), conf.get("version")
        if type(version) is not int or version < 0:
            fail("invalid public API version")
        expected_mode = "always" if arm in ("default", "always") else "off"
        is_setter = scenario == "setter"
        min_version = (version == 8 if is_setter else version == 0 if arm == "default" else version >= 1)
        if mode != expected_mode or not min_version:
            fail("public API label/resolved mode-version mismatch")
        if set(conf) != {"version", "mode", "published", "profile"} or type(conf["published"]) is not bool or conf["published"] != (version > 0) or conf["profile"] != "release":
            fail("public API configuration invalid")
    elif scenario == "fresh_load":
        if arm not in ("fresh_load", "control") or size != 0 or path != "published_always":
            fail("fresh_load/control cell invalid")
        if conf != {"version": 1, "mode": "always", "published": True, "profile": "release"}:
            fail("fresh_load must use published Always version 1")
    elif scenario == "tuple_getter":
        if arm != "default" or size != 0 or path != "public_api" or r["ops"] != 8:
            fail("tuple_getter is only its default control cell")
        if conf != {"control": "AllocCore::dbg_thp_tuple/ThpRuntime::current", "mode": "always", "runtime_version": 0, "first_config": "default"}:
            fail("tuple_getter must observe the unpublished default first-config tuple")
    else:
        fail("unknown scenario")
    if scenario == "alloc" and arm in ARMS:
        pass
    elif any(activation[k] is not None for k in COUNTERS):
        fail("activation must be null outside Sefer allocation")
    return r


def reduce_rows(rows, journal):
    expected = invocation_order()
    if journal != expected:
        fail("order journal differs from exact registered invocation order")
    actual = [{k: row[k] for k in ("sample", "scenario", "size_bytes", "path", "arm")} for row in rows]
    if actual != expected:
        fail("records differ from full invocation order journal")
    if len({(row["run_id"], row["run_attempt"], row["host"]["os"], row["host"]["arch"]) for row in rows}) != 1:
        fail("series run identity or host differs")
    grouped = {}
    for row in rows:
        grouped.setdefault((row["scenario"], row["size_bytes"], row["path"], row["sample"]), []).append(row)
    required = {(s, z, p, n) for s, z, p, _ in expected_cells() for n in SAMPLES}
    if set(grouped) != required or any(len(group) != len({r["arm"] for r in group}) for group in grouped.values()):
        fail("missing, duplicate, or extra full-matrix cell")
    for group in grouped.values():
        baseline = group[0]
        for row in group:
            exact_ops, exact_checksum = expected_ops_checksum(row["scenario"], row["size_bytes"], row["path"], row["arm"])
            if row["ops"] != exact_ops or row["checksum"] != exact_checksum:
                fail("cell ops/checksum differ from exact judge formula")
        for row in group[1:]:
            if row["ops"] != baseline["ops"] or row["checksum"] != baseline["checksum"]:
                fail("paired arms have inconsistent ops/checksum")
    series = {}
    for row in rows:
        series.setdefault((row["scenario"], row["size_bytes"], row["path"], row["arm"]), {})[row["sample"]] = row
    output = []

    def compare(scenario, size, path, arm, ref, left_series, right_series):
        nums = [left_series[n]["ns_per_op"] for n in SAMPLES]
        dens = [right_series[n]["ns_per_op"] for n in SAMPLES]
        if len(nums) != 30 or len(dens) != 30:
            fail("incomplete 30-pair series")
        deltas = [a - b for a, b in zip(nums, dens)]
        mean = statistics.fmean(deltas)
        half = tcrit_975(29) * statistics.stdev(deltas) / math.sqrt(30)
        ratios = paired_stats(nums, dens, f"{scenario}/{size}/{path}/{arm}/{ref}")
        result = {"scenario": scenario, "size_bytes": size, "path": path, "arm": arm,
                  "reference": ref, "samples": 30, "ns_delta_mean": mean,
                  "ns_delta_ci95": [mean - half, mean + half],
                  "log_ratio_geomean": ratios["geomean"],
                  "log_ratio_ci95": [ratios["ci_lo"], ratios["ci_hi"]]}
        if not all(math.isfinite(v) for v in (mean, *result["ns_delta_ci95"], ratios["geomean"], ratios["ci_lo"], ratios["ci_hi"])):
            fail("non-finite paired interval")
        output.append(result)

    for size in SIZES:
        for path in ("fresh", "hit"):
            default = series[("alloc", size, path, "default")]
            for arm in ("off", "always"):
                compare("alloc", size, path, arm, "default", series[("alloc", size, path, arm)], default)
        compare("alloc", size, "reference", "mimalloc", "external", series[("alloc", size, "reference", "mimalloc")], series[("alloc", size, "fresh", "default")])
    tuple_control = series[("tuple_getter", 0, "public_api", "default")]
    for arm in ("off", "always"):
        compare("setter", 0, "public_api", arm, "default", series[("setter", 0, "public_api", arm)], series[("setter", 0, "public_api", "default")])
        compare("getter", 0, "public_api", arm, "default", series[("getter", 0, "public_api", arm)], series[("getter", 0, "public_api", "default")])
    for arm in ARMS:
        compare("getter", 0, "public_api", arm, "tuple_getter/default", series[("getter", 0, "public_api", arm)], tuple_control)
    compare("fresh_load", 0, "published_always", "fresh_load", "control",
            series[("fresh_load", 0, "published_always", "fresh_load")],
            series[("fresh_load", 0, "published_always", "control")])
    return output


def _fixture(cell, sample):
    scenario, size, path, arm = cell
    ops, checksum = expected_ops_checksum(scenario, size, path, arm)
    config = ({"version": (8 if scenario == "setter" else 0), "mode": "always", "published": scenario == "setter", "profile": "release"} if arm == "default" and scenario != "tuple_getter" else
              {"version": 1, "mode": "off", "published": True, "profile": "release"} if arm == "off" else
              {"version": 1, "mode": "always", "published": True, "profile": "release"} if arm == "always" else
              {"allocator": "mimalloc", "sefer_activation": False} if arm == "mimalloc" else
              {"control": "AllocCore::dbg_thp_tuple/ThpRuntime::current", "mode": "always", "runtime_version": 0, "first_config": "default"})
    if scenario == "setter" and arm in ARMS:
        config.update(version=8, mode="off" if arm == "off" else "always", published=True)
    if scenario == "fresh_load":
        config = {"version": 1, "mode": "always", "published": True, "profile": "release"}
    activation = ({"segments_reserved_delta": 1, "large_cache_hits_delta": 0} if path == "fresh" else
                  {"segments_reserved_delta": 0, "large_cache_hits_delta": ops} if path == "hit" else
                  {"segments_reserved_delta": None, "large_cache_hits_delta": None})
    tweak = (sample % 5) * (1 if arm in ("off", "always") else 0)
    elapsed = (100 + tweak) * ops
    return {"schema": 1, "run_id": "selftest", "run_attempt": "1", "sample": sample,
            "scenario": scenario, "arm": arm, "size_bytes": size, "path": path, "ops": ops,
            "elapsed_ns": elapsed, "ns_per_op": elapsed / ops, "checksum": checksum,
            "validation": True, "host": {"os": "linux", "arch": "x86_64"},
            "configuration": config, "activation": activation}


def selftest():
    journal = invocation_order()
    rows = [validate_record(json.dumps(_fixture((entry["scenario"], entry["size_bytes"], entry["path"], entry["arm"]), entry["sample"]), separators=(",", ":"))) for entry in journal]
    reduced = reduce_rows(rows, journal)
    if len(reduced) != 18 or not all(math.isfinite(x["ns_delta_mean"]) and len(x["ns_delta_ci95"]) == 2 for x in reduced):
        fail("full synthetic reducer output invalid")

    def rejected_row(label, mutate, target=("alloc", SIZES[0], "fresh", "off")):
        bad_rows = [dict(r) for r in rows]
        index = next(i for i, r in enumerate(bad_rows) if (r["scenario"], r["size_bytes"], r["path"], r["arm"]) == target and r["sample"] == 1)
        mutate(bad_rows[index])
        try:
            validate_record(json.dumps(bad_rows[index], separators=(",", ":")))
        except (ValueError, json.JSONDecodeError, TypeError, KeyError):
            return
        fail("selftest accepted " + label)

    def rejected_json(label, text):
        try:
            validate_record(text)
        except (ValueError, json.JSONDecodeError, TypeError, KeyError):
            return
        fail("selftest accepted " + label)

    valid_json = json.dumps(_fixture(("alloc", SIZES[0], "fresh", "off"), 1), separators=(",", ":"))
    rejected_json("truncated JSON", valid_json[:-1])
    npo_json = '"ns_per_op":' + str(json.loads(valid_json)["ns_per_op"])
    rejected_json("NaN", valid_json.replace(npo_json, '"ns_per_op":NaN'))
    rejected_json("Infinity", valid_json.replace(npo_json, '"ns_per_op":Infinity'))
    missing_activation = json.loads(valid_json)
    del missing_activation["activation"]
    rejected_json("missing activation", json.dumps(missing_activation, separators=(",", ":")))
    rejected_json("duplicate JSON key", valid_json.replace('{"schema":1,', '{"schema":1,"schema":1,', 1))
    bool_integer = json.loads(valid_json)
    bool_integer["sample"] = True
    rejected_json("bool integer", json.dumps(bool_integer, separators=(",", ":")))

    def rejected_reducer(label, mutate_rows, mutate_journal=None):
        bad_rows = [dict(r) for r in rows]
        bad_journal = [dict(j) for j in journal]
        bad_rows, bad_journal = mutate_rows(bad_rows, bad_journal)
        if mutate_journal:
            bad_journal = mutate_journal(bad_journal)
        try:
            reduce_rows(bad_rows, bad_journal)
        except (ValueError, TypeError, KeyError):
            return
        fail("selftest accepted " + label)

    def swap_off_always(bad_rows, bad_journal):
        for row in bad_rows:
            if row["sample"] == 1 and row["scenario"] == "alloc" and row["size_bytes"] == SIZES[0] and row["path"] == "fresh" and row["arm"] in ("off", "always"):
                row["arm"] = "always" if row["arm"] == "off" else "off"
        for entry in bad_journal:
            if entry["sample"] == 1 and entry["scenario"] == "alloc" and entry["size_bytes"] == SIZES[0] and entry["path"] == "fresh" and entry["arm"] in ("off", "always"):
                entry["arm"] = "always" if entry["arm"] == "off" else "off"
        return bad_rows, bad_journal
    rejected_reducer("off/always record-label and journal-position swap", swap_off_always)
    def remove_required_cell(bad_rows, bad_journal):
        keep = lambda r: not (r["scenario"] == "alloc" and r["size_bytes"] == SIZES[0] and r["path"] == "fresh")
        return [r for r in bad_rows if keep(r)], [r for r in bad_journal if keep(r)]
    rejected_reducer("removed entire 1MiB/fresh matrix and journal entries", remove_required_cell)
    for label, mutate in (
        ("zero ops", lambda r: r.update(ops=0)),
        ("zero checksum", lambda r: r.update(checksum=0)),
        ("wrong nonzero checksum", lambda r: r.update(checksum=r["checksum"] + 1)),
        ("inconsistent ns_per_op", lambda r: r.update(ns_per_op=r["ns_per_op"] + 99)),
        ("wrong host", lambda r: r.update(host={"os": "windows", "arch": "x86_64"})),
        ("wrong resolved mode", lambda r: r["configuration"].update(mode="always")),
    ):
        rejected_row(label, mutate)
    def remove_sample(bad_rows, bad_journal):
        return ([r for r in bad_rows if not (r["scenario"] == "alloc" and r["size_bytes"] == SIZES[1] and r["path"] == "hit" and r["arm"] == "always" and r["sample"] == 30)], bad_journal)
    rejected_reducer("29-sample series", remove_sample)
    def duplicate_record(bad_rows, bad_journal):
        return (bad_rows + [dict(bad_rows[0])], bad_journal)
    rejected_reducer("duplicate record", duplicate_record)
    for label, transform in (("tampered journal", lambda j: j[:-1]), ("reordered journal", lambda j: j[1:] + j[:1])):
        rejected_reducer(label, lambda rs, js: (rs, js), transform)
    print("P367 selftest: PASS full 30-sample matrix/reducer including fresh_load/control and finite paired intervals; rejected truncated JSON, NaN, Infinity, missing activation, duplicate JSON key, bool integer, off/always label+journal swap, missing matrix/fresh_load cell, zero and wrong nonzero checksum, zero ops, inconsistent ns_per_op, 29 samples, wrong host/mode, duplicate record, and tampered/reordered journal")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--order-journal")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    try:
        if args.selftest:
            selftest()
            return
        if not args.files or not args.order_journal:
            fail("provide --order-journal and JSONL files")
        with open(args.order_journal, encoding="utf-8") as stream:
            journal = json.load(stream, object_pairs_hook=pairs_hook, parse_constant=reject_constant)
        rows = []
        for path in args.files:
            with open(path, encoding="utf-8") as stream:
                for line_no, line in enumerate(stream, 1):
                    if not line.strip():
                        fail(f"{path}:{line_no}: blank/truncated record")
                    try:
                        rows.append(validate_record(line))
                    except (ValueError, json.JSONDecodeError) as exc:
                        fail(f"{path}:{line_no}: {exc}")
        print(json.dumps(reduce_rows(rows, journal), sort_keys=True, allow_nan=False))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("INVALID: " + str(exc), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
