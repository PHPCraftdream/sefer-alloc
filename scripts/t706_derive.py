"""Validate T706 raw CSVs and report paired gates (bounded slices)."""

import csv
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path
from statistics import median
from typing import NamedTuple

HEADER = (
    "os,host,arm,sample,order,segments,wave,position,size,touched,calls,"
    "longest_ns,longest_index,total_ns,published,processed,slices,exhaustion,"
    "extra_reserved,build"
).split(",")
OSES = ("linux", "windows")
HOSTS = ("1", "2", "3")
ARMS = ("production", "bounded-clean", "control-a", "control-b", "bounded", "diagnostic")
SAMPLES = range(1, 7)
SIZES = (16, 64, 1024)
POSITIONS = ("first", "last", "none")
WAVES = ("dense", "sparse")
TOUCHES = ("touched", "untouched")
SEGMENTS = (4, 16, 64)
GRID = frozenset(product(SIZES, POSITIONS, SAMPLES, WAVES, TOUCHES, SEGMENTS, ARMS))
FILES = {f"{os_name}-{host}.csv": (os_name, host) for os_name, host in product(OSES, HOSTS)}
GROWTH_LIMIT = Fraction(3, 2)
TOTAL_LIMIT = Fraction(21, 20)
LONGEST_LIMIT_NS = 1_000_000
ASPIRATIONAL_NS = 600_000


class Invalid(ValueError):
    pass


class Run(NamedTuple):
    longest: int
    total: int
    reserved: int | None
    published: int | None


def number(row, field, minimum=0, maximum=2**128 - 1):
    text = row[field]
    if not text.isascii() or not text.isdecimal() or len(text) > 39:
        raise Invalid(f"invalid integer for {field}")
    value = int(text)
    if str(value) != text or not minimum <= value <= maximum:
        raise Invalid(f"noncanonical or out-of-range {field}")
    return value


def observers(row, segments, calls):
    arm = row["arm"]
    if arm in ("bounded", "diagnostic"):
        published = number(row, "published", 1)
        expected = published
        if number(row, "processed") != expected:
            raise Invalid(f"{arm} reclaimed-record count mismatch")
        reserved = number(row, "extra_reserved")
        if not row["exhaustion"]:
            raise Invalid(f"{arm} incomplete drain: exhaustion is blank")
        exhaustion = number(row, "exhaustion", 1, calls)
        if arm == "bounded":
            slices = number(row, "slices", segments, min(8 * segments, calls))
            if slices > 8 * segments:
                raise Invalid("bounded slice count exceeds segment budget")
            if exhaustion < segments:
                raise Invalid("bounded exhaustion violates one segment per call")
        elif row["slices"]:
            raise Invalid("diagnostic slices must be blank")
        elif (exhaustion == 1) != (row["position"] != "first"):
            raise Invalid("diagnostic exhaustion contradicts first-call sweep")
        return reserved, published
    if any((row["published"], row["processed"], row["slices"], row["exhaustion"], row["extra_reserved"])):
        raise Invalid(f"{arm} observer fields must be blank")
    return None, None


def parse(row, os_name, host):
    if (row["os"], row["host"]) != (os_name, host):
        raise Invalid("OS or host mismatch")
    arm = row["arm"]
    sample = number(row, "sample", 1, 6)
    order = number(row, "order", 1, 6)
    if ARMS[(sample + order - 2) % len(ARMS)] != arm:
        raise Invalid("invalid arm rotation")
    build = "bounded-clean" if arm in ("control-a", "control-b") else arm
    if row["build"] != build:
        raise Invalid(f"wrong build for {arm}")
    size = number(row, "size")
    segments = number(row, "segments")
    pos, wave = row["position"], row["wave"]
    key = (size, pos, sample, wave, row["touched"], segments, arm)
    if key not in GRID:
        raise Invalid("workload outside grid")
    calls = 4096 + 128 * 64
    if wave == "dense" and pos in ("first", "last"):
        calls += 4_194_304 // size
    if number(row, "calls") != calls:
        raise Invalid(f"expected {calls} calls")
    number(row, "longest_index", 0, calls - 1)
    longest = number(row, "longest_ns", 1)
    total = number(row, "total_ns", 1)
    if not longest <= total <= calls * longest:
        raise Invalid("expected longest_ns <= total_ns <= calls * longest_ns")
    reserved, published = observers(row, segments, calls)
    return key, Run(longest, total, reserved, published)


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
        for key in GRID:
            bounded = runs[key[:-1] + ("bounded",)]
            diagnostic = runs[key[:-1] + ("diagnostic",)]
            if bounded.published != diagnostic.published:
                raise Invalid("bounded/diagnostic published count mismatch")
    return data


def gate(label, statistic, value, count, limit):
    status = "PASS" if value <= limit else "FAIL"
    print(f"{label} n={count} {statistic}={value} limit={limit} {status}")
    return value <= limit


def ratio_gate(label, pairs, limit):
    value = median(Fraction(a, b) for a, b in pairs)
    print(label, "inputs", " ".join(f"{a}/{b}" for a, b in pairs))
    return gate(label, "median", value, len(pairs), limit)


def stratum(data, os_name, size, pos):
    print(f"os={os_name} size={size} position={pos}")
    growth, control_growth, total, control_total, deltas = [], [], [], [], []
    cells = {}
    spikes = dict.fromkeys(("bounded-clean", "control-a", "control-b"), 0)
    for host, sample, wave, touch in product(HOSTS, SAMPLES, WAVES, TOUCHES):
        runs = data[os_name, host]
        key = (size, pos, sample, wave, touch)
        growth.append((runs[key + (64, "bounded-clean")].longest, runs[key + (4, "bounded-clean")].longest))
        ab = runs[key + (64, "control-a")].longest * runs[key + (4, "control-b")].longest
        ba = runs[key + (64, "control-b")].longest * runs[key + (4, "control-a")].longest
        control_growth.append((max(ab, ba), min(ab, ba)))
        for segments in SEGMENTS:
            cell = key + (segments,)
            clean = runs[cell + ("bounded-clean",)]
            total.append((clean.total, runs[cell + ("production",)].total))
            control_total.append((runs[cell + ("control-a",)].total, runs[cell + ("control-b",)].total))
            bounded = runs[cell + ("bounded",)]
            diagnostic = runs[cell + ("diagnostic",)]
            deltas.append(bounded.reserved - diagnostic.reserved)
            cells.setdefault((host, wave, touch, segments), []).append(clean.longest)
            for arm in spikes:
                spikes[arm] += runs[cell + (arm,)].longest > LONGEST_LIMIT_NS
    medians = [median(Fraction(value) for value in values) for values in cells.values()]
    band = sum(ASPIRATIONAL_NS < value <= LONGEST_LIMIT_NS for value in medians)
    print("single samples over limit:", " ".join(f"{arm}={count}" for arm, count in spikes.items()))
    print(f"aspirational band cells={band} of {len(medians)} (reported, not gated)")
    candidate = (gate("absolute", "max_cell_median_ns", max(medians), len(medians), LONGEST_LIMIT_NS),
                 gate("reservation", "max_delta", max(deltas), len(deltas), 1),
                 ratio_gate("growth", growth, GROWTH_LIMIT), ratio_gate("total", total, TOTAL_LIMIT))
    controls = (ratio_gate("control_growth", control_growth, GROWTH_LIMIT),
                ratio_gate("control_total", control_total, TOTAL_LIMIT))
    return all(candidate), all(controls)


def verdict(data):
    print("Growth: bounded-clean longest 64/4; controls max(A64*B4,B64*A4)/min(A64*B4,B64*A4).")
    print("Total: bounded-clean/production; control-a/control-b.")
    print("Instrumented completion compares actual reclaimed records with published count.")
    candidate_ok = controls_ok = True
    for coords in product(OSES, SIZES, POSITIONS):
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
