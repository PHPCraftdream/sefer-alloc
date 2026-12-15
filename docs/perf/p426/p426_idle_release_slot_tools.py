#!/usr/bin/env python3
"""Fail-closed P426 explicit-call imported-results validator; no benchmark runner."""
import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

MAX_U64 = (1 << 64) - 1
PEAK_DELTA_BYTES = 64 * 1024 * 1024
FIELDS = {
    "rep", "arm", "ordinal", "cache_bytes_before", "cache_bytes_after",
    "confirmed_native_release_bytes", "rss_before_bytes", "rss_after_bytes",
    "peak_rss_bytes", "first_large_op_ns",
}


class Invalid(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise Invalid(f"non-finite JSON constant: {value}")


def reject_float(value):
    raise Invalid(f"noninteger JSON number: {value}")


def strict_loads(text):
    try:
        return json.loads(text, object_pairs_hook=unique_object,
                          parse_constant=reject_constant, parse_float=reject_float)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise Invalid(f"invalid JSON: {exc}") from exc


def u64(value, label, positive=False, nullable=False):
    if nullable and value is None:
        return
    if type(value) is not int or value < (1 if positive else 0) or value > MAX_U64:
        qualifier = "positive " if positive else ""
        raise Invalid(f"{label} must be a {qualifier}u64 integer" + (" or null" if nullable else ""))


def sample_activation(rec, arm):
    before, after = rec["cache_bytes_before"], rec["cache_bytes_after"]
    native = rec["confirmed_native_release_bytes"]
    cache_available = before is not None and after is not None
    native_available = native is not None
    cache_decrease = cache_available and before > 0 and after < before
    cache_disproves_decrease = cache_available and not cache_decrease
    cache_not_decreased = cache_available and after >= before
    if arm == "treatment":
        if native is None:
            return "UNKNOWN"
        if native == 0:
            return "TREATMENT_NOT_ACTIVATED"
        if cache_disproves_decrease:
            return "TREATMENT_NOT_ACTIVATED"
        if cache_decrease and native > 0:
            return "TREATMENT_ACTIVE"
        return "UNKNOWN"
    if cache_decrease or (native_available and native > 0):
        return "CONTROL_ACTIVATION_VIOLATION"
    if native is None:
        return "UNKNOWN"
    if cache_not_decreased and native == 0:
        return "CONTROL_INACTIVE"
    return "UNKNOWN"


def rational(value):
    value = Fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    return ordered[n // 2] if n % 2 else Fraction(ordered[n // 2 - 1] + ordered[n // 2], 2)


def validate(doc):
    if not isinstance(doc, dict) or set(doc) != {"schema_version", "scenario", "records"}:
        raise Invalid("top-level object must contain exactly schema_version, scenario, records")
    if type(doc["schema_version"]) is not int or doc["schema_version"] != 1:
        raise Invalid("schema_version must be integer 1")
    if type(doc["scenario"]) is not str or not doc["scenario"]:
        raise Invalid("scenario must be a nonempty string")
    records = doc["records"]
    if not isinstance(records, list) or len(records) != 20:
        raise Invalid("exactly 20 records (10 complete pairs) required")
    by_rep = {}
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict) or set(rec) != FIELDS:
            raise Invalid(f"record {idx}: fields must match strict schema")
        rep = idx // 2 + 1
        arms = ("treatment", "control") if rep % 2 else ("control", "treatment")
        expected_arm = arms[idx % 2]
        if type(rec["rep"]) is not int or rec["rep"] != rep:
            raise Invalid(f"record {idx}: repetitions must be contiguous and ordered 1..10")
        if type(rec["arm"]) is not str or rec["arm"] != expected_arm:
            raise Invalid(f"record {idx}: arm shoulder/order violates preregistration")
        if type(rec["ordinal"]) is not int or rec["ordinal"] != idx % 2:
            raise Invalid(f"record {idx}: ordinal must be 0 then 1 in protocol order")
        for field in ("cache_bytes_before", "cache_bytes_after", "confirmed_native_release_bytes"):
            u64(rec[field], f"record {idx} {field}", nullable=True)
        for field in ("rss_before_bytes", "rss_after_bytes", "peak_rss_bytes", "first_large_op_ns"):
            u64(rec[field], f"record {idx} {field}", positive=True)
        by_rep.setdefault(rep, {})[rec["arm"]] = rec

    per_rep = []
    treatment_nonactivation = []
    control_activation_violation = []
    unknown = []
    rss_ratios, rss_deltas, latency_ratios, latency_deltas = [], [], [], []
    peak_treatment, peak_control = [], []
    for rep in range(1, 11):
        pair = by_rep[rep]
        tr, co = pair["treatment"], pair["control"]
        tr_state, co_state = sample_activation(tr, "treatment"), sample_activation(co, "control")
        if tr_state == "TREATMENT_NOT_ACTIVATED":
            treatment_nonactivation.append(rep)
        elif tr_state == "UNKNOWN":
            unknown.append({"rep": rep, "arm": "treatment"})
        if co_state == "CONTROL_ACTIVATION_VIOLATION":
            control_activation_violation.append(rep)
        elif co_state == "UNKNOWN":
            unknown.append({"rep": rep, "arm": "control"})
        rss_ratio = Fraction(tr["rss_after_bytes"], co["rss_after_bytes"])
        rss_delta = tr["rss_after_bytes"] - co["rss_after_bytes"]
        latency_ratio = Fraction(tr["first_large_op_ns"], co["first_large_op_ns"])
        latency_delta = tr["first_large_op_ns"] - co["first_large_op_ns"]
        rss_ratios.append(rss_ratio)
        rss_deltas.append(rss_delta)
        latency_ratios.append(latency_ratio)
        latency_deltas.append(latency_delta)
        peak_treatment.append(tr["peak_rss_bytes"])
        peak_control.append(co["peak_rss_bytes"])
        per_rep.append({
            "rep": rep,
            "treatment_activation": tr_state,
            "control_activation": co_state,
            "rss_after_treatment_control_ratio": rational(rss_ratio),
            "rss_after_treatment_control_delta_bytes": rational(rss_delta),
            "first_large_op_treatment_control_ratio": rational(latency_ratio),
            "first_large_op_treatment_control_delta_ns": rational(latency_delta),
        })

    peak_treatment_median = median(peak_treatment)
    peak_control_median = median(peak_control)
    peak_ratio = Fraction(peak_treatment_median) / Fraction(peak_control_median)
    peak_delta = peak_treatment_median - peak_control_median
    peak_guard_breach = peak_treatment_median * 10 > peak_control_median * 11 and peak_delta > PEAK_DELTA_BYTES
    if treatment_nonactivation or control_activation_violation:
        status = "NOT_ACTIVATED"
    elif unknown:
        status = "UNKNOWN"
    elif peak_guard_breach:
        status = "ESCALATE"
    else:
        status = "VALID"
    return {
        "schema_version": 1,
        "scenario": doc["scenario"],
        "status": status,
        "decision": "ALLOW" if status == "VALID" else "BLOCK",
        "paired_repetitions": 10,
        "per_rep": per_rep,
        "medians": {
            "rss_after_treatment_control_ratio": rational(median(rss_ratios)),
            "rss_after_treatment_control_delta_bytes": rational(median(rss_deltas)),
            "first_large_op_treatment_control_ratio": rational(median(latency_ratios)),
            "first_large_op_treatment_control_delta_ns": rational(median(latency_deltas)),
            "peak_rss_treatment_bytes": rational(peak_treatment_median),
            "peak_rss_control_bytes": rational(peak_control_median),
            "peak_rss_treatment_control_ratio": rational(peak_ratio),
            "peak_rss_treatment_control_delta_bytes": rational(peak_delta),
        },
        "treatment_nonactivation_indices": treatment_nonactivation,
        "control_activation_violation_indices": control_activation_violation,
        "unknown_indices": unknown,
        "peak_guard_breach": peak_guard_breach,
    }


def fixture():
    records = []
    for rep in range(1, 11):
        arms = ("treatment", "control") if rep % 2 else ("control", "treatment")
        for ordinal, arm in enumerate(arms):
            before = 4096 if arm == "treatment" else 0
            after = 0
            records.append({
                "rep": rep, "arm": arm, "ordinal": ordinal,
                "cache_bytes_before": before, "cache_bytes_after": after,
            "confirmed_native_release_bytes": 1 if arm == "treatment" else 0,
                "rss_before_bytes": 100000,
                "rss_after_bytes": 96000 if arm == "treatment" else 100000,
                "peak_rss_bytes": 120000 if arm == "treatment" else 100000,
                "first_large_op_ns": 1000 + rep if arm == "treatment" else 1000,
            })
    return {"schema_version": 1, "scenario": "selftest", "records": records}


def expect_status(label, doc, status, expected_key=None, expected_values=None):
    result = validate(doc)
    if result["status"] != status:
        raise AssertionError(f"{label}: expected {status}, got {result['status']}")
    if expected_key is not None and result[expected_key] != expected_values:
        raise AssertionError(f"{label}: unexpected {expected_key}: {result[expected_key]}")
    return result


def expect_invalid(label, doc):
    try:
        validate(doc)
    except Invalid:
        return
    raise AssertionError(f"selftest expected INVALID: {label}")


def selftest():
    valid = fixture()
    result = validate(valid)
    assert result["per_rep"][0]["treatment_activation"] == "TREATMENT_ACTIVE"
    assert result["per_rep"][0]["control_activation"] == "CONTROL_INACTIVE"
    assert result["status"] == "VALID"
    assert result["per_rep"][0]["rss_after_treatment_control_ratio"] == {"numerator": 24, "denominator": 25}
    assert result["per_rep"][0]["rss_after_treatment_control_delta_bytes"] == {"numerator": -4000, "denominator": 1}
    assert result["per_rep"][0]["first_large_op_treatment_control_ratio"] == {"numerator": 1001, "denominator": 1000}
    assert result["per_rep"][0]["first_large_op_treatment_control_delta_ns"] == {"numerator": 1, "denominator": 1}
    assert result["medians"]["peak_rss_treatment_bytes"] == {"numerator": 120000, "denominator": 1}
    assert result["medians"]["peak_rss_control_bytes"] == {"numerator": 100000, "denominator": 1}
    json.dumps(result)

    one_active = fixture()
    for rec in one_active["records"]:
        if rec["arm"] == "treatment":
            rec["cache_bytes_after"] = rec["cache_bytes_before"]
            rec["confirmed_native_release_bytes"] = 0
    first_tr = one_active["records"][0]
    first_tr["cache_bytes_after"] = 0
    first_tr["confirmed_native_release_bytes"] = 1
    result = expect_status("one of ten active", one_active, "NOT_ACTIVATED", "treatment_nonactivation_indices", list(range(2, 11)))
    assert result["per_rep"][0]["treatment_activation"] == "TREATMENT_ACTIVE"
    assert result["per_rep"][0]["control_activation"] == "CONTROL_INACTIVE"
    assert result["unknown_indices"] == []

    control_active = fixture()
    control = next(r for r in control_active["records"] if r["arm"] == "control")
    control["cache_bytes_before"], control["cache_bytes_after"] = 4096, 0
    expect_status("control cache decrement", control_active, "NOT_ACTIVATED", "control_activation_violation_indices", [1])
    assert validate(control_active)["per_rep"][0]["control_activation"] == "CONTROL_ACTIVATION_VIOLATION"
    control = next(r for r in control_active["records"] if r["arm"] == "control")
    control["cache_bytes_before"], control["cache_bytes_after"] = 0, 0
    control["confirmed_native_release_bytes"] = 1
    expect_status("control native release", control_active, "NOT_ACTIVATED", "control_activation_violation_indices", [1])
    assert validate(control_active)["per_rep"][0]["control_activation"] == "CONTROL_ACTIVATION_VIOLATION"

    unavailable = fixture()
    unavailable["records"][0]["confirmed_native_release_bytes"] = None
    unavailable["records"][1]["cache_bytes_before"] = None
    unavailable["records"][1]["cache_bytes_after"] = None
    unavailable["records"][1]["confirmed_native_release_bytes"] = None
    result = expect_status("missing proof in both arms", unavailable, "UNKNOWN")
    assert result["unknown_indices"] == [{"rep": 1, "arm": "treatment"}, {"rep": 1, "arm": "control"}]

    missing_cache_zero_native = fixture()
    first_tr = missing_cache_zero_native["records"][0]
    first_tr["cache_bytes_before"] = None
    first_tr["cache_bytes_after"] = None
    first_tr["confirmed_native_release_bytes"] = 0
    result = expect_status("missing cache evidence with zero native release",
                           missing_cache_zero_native, "NOT_ACTIVATED")
    assert result["per_rep"][0]["treatment_activation"] == "TREATMENT_NOT_ACTIVATED"
    assert result["treatment_nonactivation_indices"] == [1]

    # Independently exercise each arm's active, inactive, and unknown classifications.
    native_only = fixture()
    first_tr = native_only["records"][0]
    first_tr["cache_bytes_after"] = first_tr["cache_bytes_before"]
    first_tr["confirmed_native_release_bytes"] = 1
    expect_status("treatment native proof only", native_only, "NOT_ACTIVATED",
                  "treatment_nonactivation_indices", [1])

    cache_only = fixture()
    first_tr = cache_only["records"][0]
    first_tr["cache_bytes_after"] = 0
    first_tr["confirmed_native_release_bytes"] = 0
    expect_status("treatment cache proof only", cache_only, "NOT_ACTIVATED",
                  "treatment_nonactivation_indices", [1])

    missing_native = fixture()
    first_tr = missing_native["records"][0]
    first_tr["cache_bytes_after"] = 0
    first_tr["confirmed_native_release_bytes"] = None
    result = expect_status("treatment missing native proof", missing_native, "UNKNOWN", "unknown_indices", [{"rep": 1, "arm": "treatment"}])
    assert result["per_rep"][0]["treatment_activation"] == "UNKNOWN"

    control_unknown = fixture()
    control = next(r for r in control_unknown["records"] if r["arm"] == "control")
    control["cache_bytes_before"], control["cache_bytes_after"] = 4096, 4096
    control["confirmed_native_release_bytes"] = None
    result = expect_status("control unchanged cache with missing native proof", control_unknown, "UNKNOWN",
                           "unknown_indices", [{"rep": 1, "arm": "control"}])
    assert result["per_rep"][0]["control_activation"] == "UNKNOWN"
    assert result["control_activation_violation_indices"] == []

    control_inactive = fixture()
    result = expect_status("control inactive proof", control_inactive, "VALID",
                           "control_activation_violation_indices", [])
    assert result["per_rep"][0]["control_activation"] == "CONTROL_INACTIVE"

    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 0, "confirmed_native_release_bytes": 1}, "treatment") == "TREATMENT_ACTIVE"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 1, "confirmed_native_release_bytes": 1}, "treatment") == "TREATMENT_NOT_ACTIVATED"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 0, "confirmed_native_release_bytes": 0}, "treatment") == "TREATMENT_NOT_ACTIVATED"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 0, "confirmed_native_release_bytes": None}, "treatment") == "UNKNOWN"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 1, "confirmed_native_release_bytes": 0}, "treatment") == "TREATMENT_NOT_ACTIVATED"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 1, "confirmed_native_release_bytes": 0}, "control") == "CONTROL_INACTIVE"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 0, "confirmed_native_release_bytes": 0}, "control") == "CONTROL_ACTIVATION_VIOLATION"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 1, "confirmed_native_release_bytes": 1}, "control") == "CONTROL_ACTIVATION_VIOLATION"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 1, "confirmed_native_release_bytes": None}, "control") == "UNKNOWN"
    assert sample_activation({"cache_bytes_before": 1, "cache_bytes_after": 0, "confirmed_native_release_bytes": None}, "treatment") == "UNKNOWN"
    assert sample_activation({"cache_bytes_before": 4096, "cache_bytes_after": 4096, "confirmed_native_release_bytes": None}, "control") == "UNKNOWN"
    assert sample_activation({"cache_bytes_before": 4096, "cache_bytes_after": 0, "confirmed_native_release_bytes": None}, "treatment") == "UNKNOWN"

    for constant in ("NaN", "Infinity", "-Infinity", "1e999"):
        try:
            strict_loads('{"schema_version":1,"scenario":"x","records":[],"bad":' + constant + '}')
        except Invalid:
            pass
        else:
            raise AssertionError(f"selftest expected INVALID: {constant}")
    for text in ('{"a":1,"a":2}', '{"x":NaN}', '{"x":Infinity}'):
        try:
            strict_loads(text)
        except Invalid:
            pass
        else:
            raise AssertionError("selftest expected strict parser rejection")
    expect_invalid("truncated series", {**valid, "records": valid["records"][:-1]})
    swapped = fixture()
    swapped["records"][0], swapped["records"][1] = swapped["records"][1], swapped["records"][0]
    expect_invalid("swapped shoulders/order", swapped)

    # Peak guard is dual-condition: either condition alone does not escalate.
    peak = fixture()
    for rec in peak["records"]:
        rec["peak_rss_bytes"] = 120 * 1024 * 1024 if rec["arm"] == "treatment" else 100 * 1024 * 1024
    assert validate(peak)["peak_guard_breach"] is False  # ratio > 1.10, delta < 64 MiB
    peak = fixture()
    for rec in peak["records"]:
        rec["peak_rss_bytes"] = 164 * 1024 * 1024 if rec["arm"] == "treatment" else 100 * 1024 * 1024
    assert validate(peak)["peak_guard_breach"] is False  # delta == 64 MiB is not >
    peak = fixture()
    for rec in peak["records"]:
        rec["peak_rss_bytes"] = 11_000_000_000_000_001 if rec["arm"] == "treatment" else 10_000_000_000_000_000
    result = validate(peak)
    assert result["status"] == "ESCALATE"  # exact ratio is > 1.10
    json.dumps(result)  # exact large even-sample medians remain JSON serializable
    print("SELFTEST PASS (synthetic in-memory fixture only)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true")
    group.add_argument("--validate", metavar="PATH")
    args = parser.parse_args()
    try:
        if args.selftest:
            selftest()
            return 0
        path = Path(args.validate)
        result = validate(strict_loads(path.read_text(encoding="utf-8")))
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "VALID" else 1
    except (Invalid, OSError, UnicodeError, AssertionError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
