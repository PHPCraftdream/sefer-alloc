"""Validate T715 raw CSVs and report paired gates by OS, regime and touch."""

import csv
import importlib.util
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path
from statistics import median
from typing import NamedTuple

HEADER = ("os,host,arm,sample,order,segments,regime,touch,calls,longest_ns,longest_index,total_ns,"
          "published,processed,slices,first_sweep,exhaustion,extra_reserved,copy_segments,copy_records,"
          "copy_max_ns,ordinary_max_ns,nonsweep_max_ns,copy_calls,longest_kind,build").split(",")
# Resolve the sibling explicitly under python -I, without changing sys.path.
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("t706", Path(__file__).resolve().with_name("t706_derive.py"))
t706 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t706)
OSES, HOSTS, ARMS = t706.OSES, t706.HOSTS, t706.ARMS
SAMPLES, SEGMENTS, FILES = t706.SAMPLES, t706.SEGMENTS, t706.FILES
Invalid, number, gate, ratio_gate = t706.Invalid, t706.number, t706.gate, t706.ratio_gate
REGIMES = ("single", "copy")
TOUCHES = t706.TOUCHES
CAPACITY = 4 * 1024 * 1024 // 16
SLICE_CAP = 32_768
KINDS = ("copy", "ordinary", "nonsweep")
GRID = frozenset(product(SEGMENTS, REGIMES, TOUCHES, SAMPLES, ARMS))
BUILDS = {"production": "production-fast", "control-a": "bounded-clean", "control-b": "bounded-clean"}
ORACLES = ("bounded", "diagnostic")


class Run(NamedTuple):
    longest: int
    total: int
    reserved: int | None
    published: int
    attribution: str | None


def classify(row, counts, first, last, longest, index, total):
    peaks = {kind: number(row, kind + "_max_ns") for kind in KINDS}
    for kind in KINDS:
        if bool(peaks[kind]) != bool(counts[kind]):
            raise Invalid(f"{kind}_max_ns inconsistent with class count")
    if longest != max(peaks.values()):
        raise Invalid("classified maximum mismatch")
    winners = [kind for kind in KINDS if peaks[kind] == longest]
    kind = row["longest_kind"]
    if kind not in winners:
        raise Invalid("longest_kind is not a winning class")

    # Only the endpoints are fixed; gaps between slices can be nonsweeps.
    fixed = {first: "copy" if counts["copy"] else "ordinary"}
    if last != first:
        fixed[last] = "ordinary"
    if index in fixed and fixed[index] != kind:
        raise Invalid("longest_index contradicts sweep endpoint")
    if kind != "nonsweep" and not first <= index <= last:
        raise Invalid("longest_index outside sweep window")
    fixed[index] = kind
    remaining = counts.copy()
    remaining["nonsweep"] = last - first + 1 - counts["copy"] - counts["ordinary"]
    for pos, label in fixed.items():
        if first <= pos <= last:
            remaining[label] -= 1
    if min(remaining.values()) < 0:
        raise Invalid("longest_index impossible for class counts")

    # A tied class other than the recorded first winner must peak later.
    # Reserve distinct free positions when endpoints/outside calls cannot do so.
    later = {label for pos, label in fixed.items() if pos > index}
    calls = sum(counts.values())
    if calls - 1 > max(index, last):
        later.add("nonsweep")
    needed = set(winners) - later - {kind}
    slots = max(0, last - max(index, first) - 1)
    if len(needed) > slots or any(not remaining[label] for label in needed):
        raise Invalid("longest_index cannot be first tied maximum")
    # Earlier calls in winning classes must be at least one ns below
    # their peak. Fit as many as possible into free later positions.
    earlier = sum(pos < index and label in winners for pos, label in fixed.items())
    if "nonsweep" in winners:
        earlier += min(first, index) + max(0, index - last - 1)
    earlier += max(0, sum(remaining[k] for k in winners) - slots)
    upper = sum(counts[k] * peaks[k] for k in KINDS) - earlier
    if not sum(peaks.values()) <= total <= upper:
        raise Invalid("total_ns inconsistent with class maxima")
    maxima = " ".join(f"{k}_max_ns={peaks[k]}" for k in KINDS)
    return f"{maxima} peak={'+'.join(winners)} longest_kind={kind} longest_index={index}"


def observers(row, segments, calls, longest, index, total, published):
    arm = row["arm"]
    if arm not in ORACLES:
        if any(row[field] for field in HEADER[HEADER.index("processed"):-1]):
            raise Invalid(f"{arm} observer fields must be blank")
        return None, None
    if number(row, "processed") != published:
        raise Invalid(f"{arm} reclaimed-record count mismatch")
    reserved = number(row, "extra_reserved")
    first = number(row, "first_sweep", 0, calls - 1)
    exhaustion = number(row, "exhaustion", 0, calls - 1)
    bounded = arm == "bounded"
    expected = segments * (CAPACITY // SLICE_CAP if bounded else 1)
    slices = number(row, "slices", expected, expected)
    if bounded and exhaustion < first + slices - 1:
        raise Invalid("bounded exhaustion precedes final slice")
    if not bounded and exhaustion != first:
        raise Invalid("unbounded drain must finish on first sweep")

    copying = row["regime"] == "copy"
    expected_calls = segments if arm == "bounded" else 1
    if number(row, "copy_calls") != (expected_calls if copying else 0):
        raise Invalid("copy_calls mismatch")
    if number(row, "copy_segments") != (segments if copying else 0):
        raise Invalid("copy_segments mismatch")
    records = number(row, "copy_records", 0, CAPACITY * segments)
    if (copying and records < published) or (not copying and records):
        raise Invalid("copy_records mismatch")
    sweeps = slices if bounded else 1
    copies = expected_calls if copying else 0
    counts = dict(copy=copies, ordinary=sweeps - copies, nonsweep=calls - sweeps)
    return reserved, classify(row, counts, first, exhaustion, longest, index, total)


def parse(row, os_name, host):
    if (row["os"], row["host"]) != (os_name, host):
        raise Invalid("OS or host mismatch")
    arm = row["arm"]
    sample = number(row, "sample", 1, 6)
    order = number(row, "order", 1, 6)
    if ARMS[(sample + order - 2) % len(ARMS)] != arm:
        raise Invalid("invalid arm rotation")
    build = BUILDS.get(arm, arm)
    if row["build"] != build:
        raise Invalid(f"wrong build for {arm}")
    segments = number(row, "segments")
    regime = row["regime"]
    touch = row["touch"]
    key = (segments, regime, touch, sample, arm)
    if key not in GRID:
        raise Invalid("workload outside grid")
    calls = 40960
    if number(row, "calls") != calls:
        raise Invalid(f"expected {calls} calls")
    index = number(row, "longest_index", 0, calls - 1)
    longest, total = number(row, "longest_ns", 1), number(row, "total_ns", 1)
    if not longest <= total <= calls * longest - index:
        raise Invalid("expected longest_ns <= total_ns <= calls * longest_ns")
    published = number(row, "published", 240_000 * segments, (CAPACITY - 8) * segments)
    reserved, attribution = observers(row, segments, calls, longest, index, total, published)
    return key, Run(longest, total, reserved, published, attribution)


def read_file(path, os_name, host):
    runs = {}
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            if next(reader, None) != HEADER:
                raise Invalid("header mismatch")
            for fields in reader:
                if len(fields) != len(HEADER):
                    raise Invalid("wrong field count")
                key, run = parse(dict(zip(HEADER, fields)), os_name, host)
                if key in runs:
                    raise Invalid(f"duplicate row {key}")
                runs[key] = run
        except (Invalid, csv.Error, UnicodeError) as exc:
            raise Invalid(f"{path.name}:{reader.line_num}: {exc}") from exc
    if runs.keys() != GRID:
        raise Invalid(f"{path.name}: expected {len(GRID)} rows, got {len(runs)}")
    return runs


def load(raw):
    names = {path.name for path in raw.iterdir() if path.is_file()}
    if names != FILES.keys():
        missing = sorted(FILES.keys() - names)
        raise Invalid(f"missing {', '.join(missing)}" if missing else "unexpected raw file")
    data = {key: read_file(raw / name, *key) for name, key in FILES.items()}
    for runs in data.values():
        for segments, regime, touch, sample in product(SEGMENTS, REGIMES, TOUCHES, SAMPLES):
            counts = {runs[segments, regime, touch, sample, arm].published for arm in ARMS}
            if len(counts) != 1:
                raise Invalid(f"published count mismatch: {segments} {regime} {touch} sample={sample}")
    return data


def stratum(data, os_name, regime, touch):
    print(f"os={os_name} regime={regime} touch={touch}")
    growth, control_growth, totals, control_totals = [], [], [], []
    cells = {}
    deltas = []
    for host, sample in product(HOSTS, SAMPLES):
        runs = data[os_name, host]
        growth.append((runs[64, regime, touch, sample, "bounded-clean"].longest,
                       runs[4, regime, touch, sample, "bounded-clean"].longest))
        a, b = runs[64, regime, touch, sample, "control-a"].longest, runs[4, regime, touch, sample, "control-b"].longest
        c, d = runs[64, regime, touch, sample, "control-b"].longest, runs[4, regime, touch, sample, "control-a"].longest
        control_growth.append((max(a * b, c * d), min(a * b, c * d)))
        for segments in SEGMENTS:
            bounded, diagnostic = (runs[segments, regime, touch, sample, arm] for arm in ORACLES)
            deltas.append(bounded.reserved - diagnostic.reserved)
            cell = (host, segments)
            clean = runs[segments, regime, touch, sample, "bounded-clean"]
            totals.append((clean.total, runs[segments, regime, touch, sample, "production"].total))
            control_totals.append((runs[segments, regime, touch, sample, "control-a"].total,
                                   runs[segments, regime, touch, sample, "control-b"].total))
            cells.setdefault(cell, []).append(clean.longest)
    absolute = max(median(Fraction(x) for x in values) for values in cells.values())
    candidate = (gate("reservation", "max_delta", max(deltas), len(deltas), 1),
                 gate("absolute", "max_cell_median_ns", absolute, len(cells), t706.LONGEST_LIMIT_NS),
                 ratio_gate("growth", growth, t706.GROWTH_LIMIT), ratio_gate("total", totals, t706.TOTAL_LIMIT))
    controls = (ratio_gate("control_growth", control_growth, t706.GROWTH_LIMIT),
                ratio_gate("control_total", control_totals, t706.TOTAL_LIMIT))
    return all(candidate), all(controls)


def verdict(data):
    print("Diagnostic attribution (instrumented calls only)")
    for (os_name, host), runs in data.items():
        for segments, regime, touch, sample, arm in product(SEGMENTS, REGIMES, TOUCHES, SAMPLES, ORACLES):
            run = runs[segments, regime, touch, sample, arm]
            print(f"{os_name} {regime} {touch} host={host} segments={segments} sample={sample} "
                  f"arm={arm} {run.attribution}")
    print("Clean timing gates and paired reservation gate")
    candidate_ok = controls_ok = True
    for coords in product(OSES, REGIMES, TOUCHES):
        candidate, controls = stratum(data, *coords)
        candidate_ok &= candidate
        controls_ok &= controls
    if not controls_ok:
        return "UNDECIDED"
    return "GO" if candidate_ok else "FAIL"


def main(raw, measurement_failed=False):
    try:
        if measurement_failed:
            raise Invalid("measurement failed")
        data = load(raw)
    except (Invalid, OSError) as exc:
        reason = exc.strerror if isinstance(exc, OSError) else str(exc)
        print(f"Rejected: {reason}")
        print("UNDECIDED")
        return 1
    print(verdict(data))
    return 0


if __name__ == "__main__":
    flag = "--measurement-failed"
    if len(sys.argv) < 2 or sys.argv[1] == flag or sys.argv[2:] not in ([], [flag]):
        sys.exit("Expected RAW_DIR [--measurement-failed]")
    sys.exit(main(Path(sys.argv[1]), measurement_failed=len(sys.argv) == 3))
