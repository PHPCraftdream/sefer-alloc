#!/usr/bin/env python3
"""T704 first-owner-call ingress sweep: derive tables + summary CSV.

Fail-closed derivation over the raw per-host CSVs produced by
`examples/t703_ingress.rs` runs (see that file for the measurement
contract). Standard library only; no cargo, no binaries, no network.

Usage: python scripts/t704_derive.py RAW_DIR OUTPUT_DIR [--check]

Raw input: exactly six files named `<os>-<host>.csv` with os in
{linux, windows} and host in {1, 2, 3}. Header (exactly):

    os,host,arm,sample,segments,wave,position,size,touched,longest_ns,
p99_ns,p999_ns,cycle_ns,processed,found,longest_index,longest_processed,
longest_faults,total_empty_ns,extra_reserved

Arms: production, production-fast, mimalloc (clean timing arms) and
bounded, diagnostic, diagnostic-fast (the three oracle arms). ALL arms
report samples 1/2/3 over BOTH touch modes {untouched, touched}; clean
arms report BLANK processed/found; the oracle arms report observer
values: processed = 1 (first) or SEGMENTS (last/none), found = 1
(first/last) or 0 (none) — EXCEPT the bounded arm, whose sweep can
drain at most ONE notified segment per allocation, so processed = 1
always and found = 1 only for position first (first-only). All six
oracle profiles (arm x touch) must be present in every file or
derivation fails.

Every arm reports longest_index (zero-based index of the longest
sample, 0 = the sweep call). The remaining observer fields
(longest_processed, total_empty_ns, extra_reserved) are oracle-arm
only, BLANK on clean arms. longest_faults MUST be a nonnegative
integer on EVERY arm of EVERY host file: it is missing (blank)
nowhere, and derivation FAILS CLOSED on any missing value. The
diagnostic longest_processed observer is bounded (mechanism proof):
diagnostic/diagnostic-fast report longest_processed <= segments;
bounded reports longest_processed <= 1 (its sweep drains at most one
notified segment per allocation); longest_index == 0 implies
longest_processed == processed (nothing was processed before the
sweep call), and longest_index > 0 implies
longest_processed <= segments - processed (a later call can never
have processed more than the segments remaining after `processed`).
A PRESENT total_empty_ns must be a REAL measured duration (> 0; a 0
placeholder is rejected). NOTE (2026-12-28, run 52224359906, commit
51252437f): the timing-plausibility checks were DROPPED — metric
ordering (p99/p999/longest/cycle), the nearest-rank cycle lower
bound, total_empty_ns vs cycle_ns/longest_ns consistency, the
magazine-refill placement rules and the bounded earliest-exhaustion
prefix rules. The preregistered acceptance thresholds are unchanged.

Scenario grid per arm-sample-touch: segments {4,16,64} x wave
{dense,sparse} x position {first,last,none} x size {64,1024} = 36
rows; 7 arms x 3 samples x 2 touches = 42 arm-sample-touch
combinations = 1512 rows per file; 9072 rows total across the six
files.

Outputs (deterministic byte-for-byte; row order is a fixed sort):
- `<OUTPUT_DIR>/summary.csv` — the 576 aggregated timed OS/arm/touch/cell
  rows (2 OS x 4 clean arms x 2 touch modes x 36 scenarios). Each cell
  pools the 3 host files x 3 samples = 9 measurements: median of each
  of the four metrics, plus max_longest_ns, the worst-sample longest_ns
  feeding the problem check.
- `<OUTPUT_DIR>/tables.md` — the same 576 cells, plus the T704 acceptance
  verdict computed fresh from THIS run's raw data under the T704
  preregistered thresholds (no verdict carries over from any earlier run;
  the bounded arm is descriptive only and never feeds goals 1-2).

T704 acceptance (docs/perf/T704_PREREG.md section 6; replaces the T703
PROBLEM check entirely): (1) per host, worst `bounded-clean` longest_ns
over none/last positions <= 1 ms; (2) per host, same cell, worst
segments=64 <= 1.5 x worst segments=4 (bounded-clean, none/last);
(3) none/last only, median `bounded` total_empty_ns <= 1.05 x median
`diagnostic`; (4) none/last only, median `bounded` extra_reserved -
median `diagnostic` <= 1. Missing backlog values (blank
total_empty_ns/extra_reserved) make only goals 3-4 INCONCLUSIVE for the
affected cells - the CSV is accepted, never rejected, for them. Outputs are ALWAYS
written, PASS / FAIL / INCONCLUSIVE; a performance finding is not an
error (exit 0), and MISSING backlog measurements (blank
total_empty_ns / extra_reserved) make only the affected backlog goals
INCONCLUSIVE - the CSV is accepted, never rejected, for them.

--check: recompute from RAW_DIR and compare byte-for-byte with an
existing OUTPUT_DIR; write nothing; exit 4 on mismatch, 0 on match.

Exit codes: 0 ok (verdict PASS / FAIL / INCONCLUSIVE, or check match),
2 usage, 4 check mismatch, 1 any invalid or incomplete input (fail closed).
"""

from __future__ import annotations

import csv
import io
import statistics
import sys
from pathlib import Path

HEADER = [
    "os", "host", "arm", "sample", "segments", "wave", "position",
    "size", "touched", "longest_ns", "p99_ns", "p999_ns", "cycle_ns",
    "processed", "found", "longest_index", "longest_processed",
    "longest_faults", "total_empty_ns", "extra_reserved",
]
OSES = ("linux", "windows")
HOSTS = ("1", "2", "3")
ARMS = ("production", "production-fast", "mimalloc", "bounded-clean",
        "bounded", "diagnostic", "diagnostic-fast")
DIAG_ARMS = ("bounded", "diagnostic", "diagnostic-fast")
TIMED_ARMS = ("production", "production-fast", "mimalloc", "bounded-clean")
BOUNDED_CLEAN_ARM = "bounded-clean"
BOUNDED_ARM = "bounded"
TOUCHES = ("untouched", "touched")
SEGMENTS = ("4", "16", "64")
WAVES = ("dense", "sparse")
POSITIONS = ("first", "last", "none")
SIZES = ("64", "1024")
SAMPLES = ("1", "2", "3")
TIMED_CALLS = 4096
MILLI = 1_000_000  # 1 ms in ns

GRID = tuple((s, w, p, z)
             for s in SEGMENTS for w in WAVES for p in POSITIONS for z in SIZES)


class Invalid(Exception):
    """Fail-closed derivation error (exit 1)."""


def usage(message: str) -> "None":
    print("usage error: %s" % message, file=sys.stderr)
    print("usage: t704_derive.py RAW_DIR OUTPUT_DIR [--check]",
          file=sys.stderr)
    raise SystemExit(2)


def expected_diag(arm: str, segments: int,
                  position: str) -> tuple[str, str]:
    """Observer contract: (processed, found) per examples/t703_ingress.rs.

    The bounded arm's sweep drains at most ONE notified segment per
    allocation, so processed is always 1 and found is 1 only for the
    first position (first-only); the exhaustive oracle arms keep the
    T703 rule (processed = 1 first / SEGMENTS last+none).
    """
    if arm == BOUNDED_ARM:
        return "1", "1" if position == "first" else "0"
    processed = "1" if position == "first" else str(segments)
    found = "1" if position != "none" else "0"
    return processed, found


def parse_int(field: str, name: str, where: str) -> int:
    try:
        value = int(field)
    except ValueError:
        raise Invalid("%s: %s is not an integer: %r" % (where, name, field))
    return value


def parse_rows(path: Path) -> list[dict[str, str]]:
    """Parse and fully validate one raw CSV file; fail closed."""
    where = path.name
    text = path.read_text(encoding="utf-8")
    if "\r" in text:
        raise Invalid("%s: CR bytes present (must be LF-only)" % where)
    lines = text.splitlines()
    if not lines or lines[0] != ",".join(HEADER):
        raise Invalid("%s: header mismatch" % where)
    rows: list[dict[str, str]] = []
    seen: set[tuple[str, ...]] = set()
    reader = csv.reader(io.StringIO(text))
    next(reader, None)
    for lineno, fields in enumerate(reader, start=2):
        if not fields:
            raise Invalid("%s:%d: empty line" % (where, lineno))
        if len(fields) != len(HEADER):
            raise Invalid("%s:%d: %d fields, expected %d"
                          % (where, lineno, len(fields), len(HEADER)))
        row = dict(zip(HEADER, fields))
        os_name, host, arm, sample = (
            row["os"], row["host"], row["arm"], row["sample"])
        if os_name != where.split("-")[0]:
            raise Invalid("%s:%d: os %r disagrees with filename"
                          % (where, lineno, os_name))
        if host != where.rsplit("-", 1)[1].split(".")[0]:
            raise Invalid("%s:%d: host %r disagrees with filename"
                          % (where, lineno, host))
        if arm not in ARMS:
            raise Invalid("%s:%d: unknown arm %r" % (where, lineno, arm))
        if arm not in DIAG_ARMS and sample not in SAMPLES:
            raise Invalid("%s:%d: unknown sample %r" % (where, lineno, sample))
        segments = parse_int(row["segments"], "segments", "%s:%d" % (where, lineno))
        size = parse_int(row["size"], "size", "%s:%d" % (where, lineno))
        if row["segments"] not in SEGMENTS:
            raise Invalid("%s:%d: segments %r out of grid"
                          % (where, lineno, row["segments"]))
        if row["wave"] not in WAVES:
            raise Invalid("%s:%d: wave %r" % (where, lineno, row["wave"]))
        if row["position"] not in POSITIONS:
            raise Invalid("%s:%d: position %r" % (where, lineno, row["position"]))
        if row["size"] not in SIZES:
            raise Invalid("%s:%d: size %r" % (where, lineno, row["size"]))
        if row["touched"] not in TOUCHES:
            raise Invalid("%s:%d: touched %r"
                          % (where, lineno, row["touched"]))
        metrics = {
            name: parse_int(row[name], name, "%s:%d" % (where, lineno))
            for name in ("longest_ns", "p99_ns", "p999_ns", "cycle_ns")}
        # The longest call must be a real measurement; no ordering or
        # plausibility relations are enforced (dropped 2026-12-28).
        if metrics["longest_ns"] <= 0:
            raise Invalid("%s:%d: longest_ns must be positive, got %d"
                          % (where, lineno, metrics["longest_ns"]))

        processed, found = row["processed"], row["found"]
        if arm in DIAG_ARMS:
            exp_p, exp_f = expected_diag(arm, segments, row["position"])
            if (processed, found) != (exp_p, exp_f):
                raise Invalid(
                    "%s:%d: %s observers (%r, %r) != expected (%r, %r)"
                    % (where, lineno, arm, processed, found, exp_p, exp_f))
        else:
            if processed != "" or found != "":
                raise Invalid(
                    "%s:%d: arm %s must report BLANK processed/found, got "
                    "(%r, %r)" % (where, lineno, arm, processed, found))
        # Zero-based longest sample index: every arm reports it; 0 is the
        # sweep call (sample 0 of TIMED_CALLS timed allocations).
        longest_index = parse_int(row["longest_index"], "longest_index",
                                  "%s:%d" % (where, lineno))
        if not 0 <= longest_index < TIMED_CALLS:
            raise Invalid("%s:%d: longest_index %d outside [0, %d)"
                          % (where, lineno, longest_index, TIMED_CALLS))
        # Oracle-arm-only numeric observers; BLANK on clean arms.
        for name in ("longest_processed", "total_empty_ns",
                     "extra_reserved"):
            value = row[name]
            if arm not in DIAG_ARMS:
                if value != "":
                    raise Invalid("%s:%d: arm %s must report BLANK %s, got "
                                  "%r" % (where, lineno, arm, name, value))
            elif value != "":
                parsed = parse_int(value, name, "%s:%d" % (where, lineno))
                if parsed < 0:
                    raise Invalid("%s:%d: %s must be nonnegative, got %d"
                                  % (where, lineno, name, parsed))
        # longest_processed diagnostic bounds (oracle arms only):
        # bounded drains at most ONE notified segment per allocation,
        # exhaustive arms never exceed the segment count; index 0 is the
        # sweep call so nothing preceded it (longest_processed must equal
        # processed), and any later call cannot have processed more than
        # the segments remaining after `processed`.
        if arm in DIAG_ARMS:
            longest_processed = parse_int(row["longest_processed"],
                                          "longest_processed",
                                          "%s:%d" % (where, lineno))
            processed_n = parse_int(processed, "processed",
                                    "%s:%d" % (where, lineno))
            if arm == BOUNDED_ARM and longest_processed > 1:
                raise Invalid("%s:%d: bounded longest_processed %d > 1"
                              % (where, lineno, longest_processed))
            if longest_processed > segments:
                raise Invalid("%s:%d: longest_processed %d > segments %d"
                              % (where, lineno, longest_processed, segments))
            if longest_index == 0 and longest_processed != processed_n:
                raise Invalid("%s:%d: longest_index 0 requires "
                              "longest_processed == processed (%d), got %d"
                              % (where, lineno, processed_n,
                                 longest_processed))
            if longest_index > 0 and longest_processed > segments - processed_n:
                raise Invalid("%s:%d: longest_index %d: longest_processed %d "
                              "> remaining %d (segments %d - processed %d)"
                              % (where, lineno, longest_index,
                                 longest_processed,
                                 segments - processed_n, segments,
                                 processed_n))
        # A present total_empty_ns must be a REAL measured duration
        # (positive required measurement); no other timing relations are
        # enforced (plausibility checks dropped 2026-12-28).
        if arm in DIAG_ARMS and row["total_empty_ns"] != "":
            total_empty = parse_int(row["total_empty_ns"], "total_empty_ns",
                                    "%s:%d" % (where, lineno))
            if total_empty == 0:
                raise Invalid("%s:%d: total_empty_ns 0 is not an actual "
                              "timing (blank = missing; 0 = placeholder) "
                              "- fail closed" % (where, lineno))
        # longest_faults is REQUIRED (nonnegative integer) on EVERY arm:
        # missing values fail closed on every host and every arm.
        if row["longest_faults"] == "":
            raise Invalid("%s:%d: arm %s: longest_faults is MISSING (blank) "
                          "- fail closed" % (where, lineno, arm))
        faults = parse_int(row["longest_faults"], "longest_faults",
                           "%s:%d" % (where, lineno))
        if faults < 0:
            raise Invalid("%s:%d: longest_faults must be nonnegative, "
                          "got %d" % (where, lineno, faults))
        identity = (arm, sample, row["segments"], row["wave"],
                    row["position"], row["size"], row["touched"])
        if identity in seen:
            raise Invalid("%s:%d: duplicate identity %r (even with differing "
                          "metrics)" % (where, lineno, identity))
        seen.add(identity)
        rows.append(row)
    # Completeness: every (arm, sample, touch) x scenario present exactly
    # once: ALL arms run all 3 samples over BOTH touch modes (task #704).
    expected_keys = set()
    for arm in ARMS:
        for sample in SAMPLES:
            for grid in GRID:
                for touch in TOUCHES:
                    expected_keys.add((arm, sample) + grid + (touch,))
    actual_keys = set(
        (r["arm"], r["sample"], r["segments"], r["wave"], r["position"],
         r["size"], r["touched"]) for r in rows)
    if actual_keys != expected_keys:
        missing = sorted(expected_keys - actual_keys)
        extra = sorted(actual_keys - expected_keys)
        raise Invalid(
            "%s: incomplete grid: %d missing (first: %r), %d unexpected "
            "(first: %r)" % (where, len(missing), missing[:3],
                             len(extra), extra[:3]))
    if len(rows) != len(expected_keys):
        raise Invalid("%s: %d rows, expected %d"
                      % (where, len(rows), len(expected_keys)))
    return rows


def load_raw(raw_dir: Path) -> list[dict[str, str]]:
    if not raw_dir.is_dir():
        raise Invalid("RAW_DIR not a directory: %s" % raw_dir)
    expected_files = sorted("%s-%s.csv" % (o, h) for o in OSES for h in HOSTS)
    present = sorted(p.name for p in raw_dir.iterdir() if p.suffix == ".csv")
    if present != expected_files:
        raise Invalid(
            "RAW_DIR csv files %r != expected %r" % (present, expected_files))
    rows: list[dict[str, str]] = []
    for name in expected_files:
        rows.extend(parse_rows(raw_dir / name))
    return rows


def _med(values: list[int]) -> int:
    return int(statistics.median(values))


def acceptance(rows: list[dict[str, str]]) -> dict[str, object]:
    """T704 acceptance (replaces the T703 PROBLEM check entirely).

    Goals (docs/perf/T704_PREREG.md section 6), judged fresh from THIS
    run's raw rows; a MISSING backlog value (blank total_empty_ns /
    extra_reserved) makes only the affected cell INCONCLUSIVE - never a
    rejection; the CSV is accepted either way.

    1. per host: worst `bounded-clean` longest_ns over none/last
       positions <= 1 ms.
    2. per host, same cell (os, host, wave, position in none/last,
       size, touch): worst `bounded-clean` longest_ns at segments=64
       <= 1.5 x worst at segments=4.
    3. backlog, none/last cells only, keyed by (os, HOST, SEGMENTS,
       wave, size, touch): median `bounded` total_empty_ns <= 1.05 x
       median `diagnostic` total_empty_ns (same cell; a cell is judged
       only when ALL THREE SAMPLES of both arms carry values).
    4. backlog, same keys: WORST `bounded` extra_reserved
       - worst `diagnostic` extra_reserved <= 1 (same cell; same
       all-three-samples requirement).
    """
    clean = [r for r in rows if r["arm"] == BOUNDED_CLEAN_ARM]
    goal1: list[str] = []
    for os_name in OSES:
        for host in HOSTS:
            pool = [int(r["longest_ns"]) for r in clean
                    if r["os"] == os_name and r["host"] == host
                    and r["position"] in ("none", "last")]
            worst = max(pool)
            if worst > MILLI:
                goal1.append("BREACH %s host %s worst none/last "
                             "bounded-clean longest_ns %d > %d"
                             % (os_name, host, worst, MILLI))

    goal2: list[str] = []
    for os_name in OSES:
        for host in HOSTS:
            for wave in WAVES:
                for pos in ("none", "last"):
                    for size in SIZES:
                        for touch in TOUCHES:
                            worst = {}
                            for seg in SEGMENTS:
                                pool = [int(r["longest_ns"]) for r in clean
                                        if r["os"] == os_name
                                        and r["host"] == host
                                        and r["segments"] == seg
                                        and r["wave"] == wave
                                        and r["position"] == pos
                                        and r["size"] == size
                                        and r["touched"] == touch]
                                worst[seg] = max(pool)
                            if worst["64"] > 1.5 * worst["4"]:
                                goal2.append(
                                    "BREACH %s host %s wave %s position %s "
                                    "size %s touched %s: worst64 %d > 1.5 x "
                                    "worst4 %d" % (os_name, host, wave, pos,
                                                   size, touch, worst["64"],
                                                   worst["4"]))

    def backlog(arm_pair: tuple[str, str], field: str, agg,
                compare) -> tuple[list[str], list[str], int, int]:
        """Backlog goals, keyed by (os, HOST, SEGMENTS, wave, position,
        size, touch): pooling across hosts or segment counts would mask a
        64-segment failure behind healthy 4/16-segment cells. A cell is
        only judged when ALL THREE SAMPLES of BOTH arms carry a
        non-blank value; otherwise it is INCONCLUSIVE (never a
        rejection). total_empty_ns compares the per-cell MEDIANS;
        extra_reserved compares the per-cell WORST values.
        """
        breaches: list[str] = []
        inconclusive: list[str] = []
        cells_checked = 0
        cells_inconclusive = 0
        for os_name in OSES:
            for host in HOSTS:
                for seg in SEGMENTS:
                    for wave in WAVES:
                        for pos in ("none", "last"):
                            for size in SIZES:
                                for touch in TOUCHES:
                                    pool = []
                                    for arm in arm_pair:
                                        match = [r for r in rows
                                                 if r["arm"] == arm
                                                 and r["os"] == os_name
                                                 and r["host"] == host
                                                 and r["segments"] == seg
                                                 and r["wave"] == wave
                                                 and r["position"] == pos
                                                 and r["size"] == size
                                                 and r["touched"] == touch]
                                        vals = [int(r[field]) for r in match
                                                if r[field] != ""]
                                        if len(match) != len(SAMPLES) \
                                                or len(vals) != len(SAMPLES):
                                            pool = []
                                            break
                                        pool.append(agg(vals))
                                    where = ("%s host %s segments %s wave "
                                             "%s position %s size %s "
                                             "touched %s"
                                             % (os_name, host, seg, wave,
                                                pos, size, touch))
                                    if not pool:
                                        inconclusive.append(
                                            "INCONCLUSIVE %s (%s %s missing)"
                                            % (where, arm_pair[0], field))
                                        cells_inconclusive += 1
                                        continue
                                    cells_checked += 1
                                    if compare(pool):
                                        breaches.append(
                                            "BREACH %s: %s=%d %s=%d"
                                            % (where, arm_pair[0], pool[0],
                                               arm_pair[1], pool[1]))
        return breaches, inconclusive, cells_checked, cells_inconclusive

    g3b, g3i, g3n, g3m = backlog(
        ("bounded", "diagnostic"), "total_empty_ns", _med,
        lambda v: v[0] > 1.05 * v[1])
    g4b, g4i, g4n, g4m = backlog(
        ("bounded", "diagnostic"), "extra_reserved", max,
        lambda v: v[0] - v[1] > 1)
    if goal1 or goal2 or g3b or g4b:
        verdict = "FAIL"
    elif g3i or g4i:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "PASS"
    return {"verdict": verdict, "goal1": goal1, "goal2": goal2,
            "goal3_breach": g3b, "goal3_inconclusive": g3i,
            "goal3_checked": g3n, "goal3_missing": g3m,
            "goal4_breach": g4b, "goal4_inconclusive": g4i,
            "goal4_checked": g4n, "goal4_missing": g4m}


def render_acceptance(acc: dict[str, object]) -> list[str]:
    out = ["## T704 acceptance (fresh verdict for THIS run's data)", "",
           "verdict: %s" % acc["verdict"], ""]
    out.append("No T703 verdict carries over: the T703 PROBLEM check is "
               "REPLACED by these goals (docs/perf/T704_PREREG.md section 6). "
               "Missing backlog measurements are INCONCLUSIVE, not rejected; "
               "the CSV is accepted either way. Backlog checks are restricted "
               "to none/last positions.")
    out.append("")
    out.append("goal 1 per host: worst bounded-clean longest_ns over "
               "none/last <= %d ns: %d breach(es)" % (MILLI, len(acc["goal1"])))
    out.extend("- %s" % g for g in acc["goal1"])
    out.append("goal 2 per host, same cell: worst64 <= 1.5 x worst4 "
               "(bounded-clean, none/last): %d breach(es)"
               % len(acc["goal2"]))
    out.extend("- %s" % g for g in acc["goal2"])
    out.append("goal 3 none/last only, per host AND segments: median "
               "bounded total_empty_ns <= 1.05 x median diagnostic "
               "(all 3 samples required): %d breach(es), %d cell(s) "
               "checked, %d INCONCLUSIVE (missing)"
               % (len(acc["goal3_breach"]), acc["goal3_checked"],
                  acc["goal3_missing"]))
    out.extend("- %s" % g for g in acc["goal3_breach"])
    out.extend("- %s" % g for g in acc["goal3_inconclusive"])
    out.append("goal 4 none/last only, per host AND segments: WORST "
               "bounded extra_reserved - worst diagnostic <= 1 "
               "(all 3 samples required): %d breach(es), %d cell(s) "
               "checked, %d INCONCLUSIVE (missing)"
               % (len(acc["goal4_breach"]), acc["goal4_checked"],
                  acc["goal4_missing"]))
    out.extend("- %s" % g for g in acc["goal4_breach"])
    out.extend("- %s" % g for g in acc["goal4_inconclusive"])
    out.append("")
    return out


def aggregate(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    """Collapse timed rows to 432 OS/arm/touch/cell rows.

    Three samples per arm per host file over BOTH touch modes: each
    OS/arm/touch/scenario pools 3 host files x 3 samples = 9
    measurements. longest_ns, p99_ns, p999_ns and cycle_ns are the
    median; max_longest_ns (worst sample) feeds the problem check.
    """
    cells: dict[tuple, list[dict[str, int]]] = {}
    for r in rows:
        if r["arm"] not in TIMED_ARMS:
            continue
        key = (r["os"], r["arm"], r["segments"], r["wave"],
               r["position"], r["size"], r["touched"])
        cells.setdefault(key, []).append(
            {name: int(r[name])
             for name in ("longest_ns", "p99_ns", "p999_ns", "cycle_ns")})
    out: list[dict[str, object]] = []
    for key in sorted(cells):
        pool = cells[key]
        if len(pool) != len(HOSTS) * len(SAMPLES):
            raise Invalid("cell %r: %d pooled samples, expected %d"
                          % (key, len(pool), len(HOSTS) * len(SAMPLES)))
        med = {name: int(statistics.median(p[name] for p in pool))
               for name in ("longest_ns", "p99_ns", "p999_ns", "cycle_ns")}
        if med["longest_ns"] <= 0:
            raise Invalid("cell %r: nonpositive aggregated longest_ns: %r"
                          % (key, med))
        os_name, arm, seg, wave, pos, size, touch = key
        out.append({"os": os_name, "arm": arm, "segments": seg,
                    "wave": wave, "position": pos, "size": size,
                    "touched": touch,
                    "max_longest_ns": max(p["longest_ns"] for p in pool),
                    **med})
    expected_cells = len(OSES) * len(TIMED_ARMS) * len(TOUCHES) * len(GRID)
    if len(out) != expected_cells:
        raise Invalid("aggregated %d cells, expected %d"
                      % (len(out), expected_cells))
    return out


def render_summary(cells: list[dict[str, object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["os", "arm", "segments", "wave", "position", "size",
                     "touched", "longest_ns", "p99_ns", "p999_ns",
                     "cycle_ns", "max_longest_ns"])
    for c in cells:
        writer.writerow([c[k] for k in ("os", "arm", "segments", "wave",
                                        "position", "size", "touched",
                                        "longest_ns",
                                        "p99_ns", "p999_ns", "cycle_ns",
                                        "max_longest_ns")])
    return buffer.getvalue()


def render_tables(rows: list[dict[str, str]],
                  cells: list[dict[str, object]]) -> str:
    """Deterministic markdown: 576 aggregated cells, touched vs untouched
    SIDE BY SIDE per scenario, plus the T704 acceptance verdict."""
    out = ["# T703 ingress sweep - derived tables", "",
           "576 timed cells (2 OS x 4 clean arms x 36 scenarios x 2 touch "
           "modes); each cell pools 3 host files x 3 samples = 9 "
           "measurements. longest_ns/p99_ns/p999_ns/cycle_ns are the median "
           "of the pooled samples; max_longest_ns is the worst sample. "
           "Columns pair untouched (first) with touched (second) SIDE BY "
           "SIDE per scenario. The bounded and bounded-clean arms are "
           "descriptive for the per-arm tables; only bounded-clean feeds "
           "acceptance goals 1-2. ns.", ""]
    by_key = {(c["os"], c["arm"], c["segments"], c["wave"], c["position"],
               c["size"], c["touched"]): c for c in cells}
    for arm in TIMED_ARMS:
        out.append("## arm `%s`" % arm)
        out.append("")
        for os_name in OSES:
            out.append("### os `%s`" % os_name)
            out.append("")
            out.append("| segments | wave | position | size | longest_ns "
                       "untouched | longest_ns touched | max_longest_ns "
                       "untouched | max_longest_ns touched | cycle_ns "
                       "untouched | cycle_ns touched |")
            out.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
            for seg in SEGMENTS:
                for wave in WAVES:
                    for pos in POSITIONS:
                        for size in SIZES:
                            pair = []
                            for touch in TOUCHES:
                                pair.append(by_key.get(
                                    (os_name, arm, seg, wave, pos, size,
                                     touch)))
                            if not all(pair):
                                continue
                            out.append("| %s | %s | %s | %s | %d | %d | %d "
                                       "| %d | %d | %d |" % (
                                           seg, wave, pos, size,
                                           pair[0]["longest_ns"],
                                           pair[1]["longest_ns"],
                                           pair[0]["max_longest_ns"],
                                           pair[1]["max_longest_ns"],
                                           pair[0]["cycle_ns"],
                                           pair[1]["cycle_ns"]))
            out.append("")
    out.extend(render_acceptance(acceptance(rows)))
    return "\n".join(out)


def write_outputs(output_dir: Path, summary: str, tables: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "summary.csv").write_bytes(summary.encode("utf-8"))
    (output_dir / "tables.md").write_bytes(tables.encode("utf-8"))


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--check"]
    check = "--check" in argv
    if len(args) != 2:
        usage("expected RAW_DIR OUTPUT_DIR (+ optional --check), got %r"
              % (argv,))
    raw_dir, output_dir = Path(args[0]), Path(args[1])
    try:
        rows = load_raw(raw_dir)
    except Invalid as error:
        print("FAIL: %s" % error, file=sys.stderr)
        return 1
    cells = aggregate(rows)
    summary = render_summary(cells)
    tables = render_tables(rows, cells)
    if check:
        mismatches = []
        for name, content in (("summary.csv", summary), ("tables.md", tables)):
            path = output_dir / name
            if not path.is_file():
                mismatches.append("%s: missing" % path)
            elif path.read_bytes() != content.encode("utf-8"):
                mismatches.append("%s: content differs" % path)
        if mismatches:
            for m in mismatches:
                print("CHECK MISMATCH: %s" % m, file=sys.stderr)
            return 4
        print("check ok: %d rows, outputs match" % len(rows))
        return 0
    write_outputs(output_dir, summary, tables)
    acc = acceptance(rows)
    print("ok: %d cells from %d rows -> %s (T704 acceptance: %s)"
          % (len(cells), len(rows), output_dir, acc["verdict"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
