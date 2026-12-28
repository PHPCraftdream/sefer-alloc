#!/usr/bin/env python3
"""T703 first-owner-call ingress sweep: derive tables + summary CSV.

Fail-closed derivation over the raw per-host CSVs produced by
`examples/t703_ingress.rs` runs (see that file for the measurement
contract). Standard library only; no cargo, no binaries, no network.

Usage: python scripts/t703_derive.py RAW_DIR OUTPUT_DIR [--check]

Raw input: exactly six files named `<os>-<host>.csv` with os in
{linux, windows} and host in {1, 2, 3}. Header (exactly):

    os,host,arm,sample,segments,wave,position,size,longest_ns,\
p99_ns,p999_ns,cycle_ns,processed,found

Arms: production, production-fast, mimalloc, diagnostic and
diagnostic-fast (the two oracle arms, identical contract).
production/production-fast/mimalloc report samples 1/2/3 with BLANK
processed/found (clean timing arms); diagnostic and diagnostic-fast
report sample 1 ONLY with observer values: processed = 1 (first) or
SEGMENTS (last/none), found = 1 (first/last) or 0 (none). BOTH oracle
profiles must be present in every file or derivation fails.

Scenario grid per arm-sample: segments {4,16,64} x wave {dense,sparse}
x position {first,last,none} x size {64,1024} = 36 rows; timed arms x
3 samples = 9 arm-sample combinations (324 timed rows) + 72 diagnostic
rows (36 per oracle profile) = 396 rows per file; 2376 rows total
across the six files.

Outputs (deterministic byte-for-byte; row order is a fixed sort):
- `<OUTPUT_DIR>/summary.csv` — the 216 aggregated timed OS/arm/cell
  rows (2 OS x 3 timing arms x 36 scenarios). Each cell pools the
  3 host files x 3 samples = 9 measurements: median
  of each of the four metrics, plus max_longest_ns, the worst-sample
  longest_ns feeding the problem check.
- `<OUTPUT_DIR>/tables.md` — the same 216 cells, plus the
  preregistered problem check verdict.

Preregistered problem (docs/perf/T703_PREREG.md): any production-arm
cell whose worst-sample longest_ns is strictly greater than 1,000,000
ns (1 ms) on either OS makes the verdict PROBLEM. Outputs are ALWAYS
written, PROBLEM or OK; a performance finding is not an error (exit 0).

--check: recompute from RAW_DIR and compare byte-for-byte with an
existing OUTPUT_DIR; write nothing; exit 4 on mismatch, 0 on match.

Exit codes: 0 ok (PROBLEM or OK) / check match, 2 usage,
4 check mismatch, 1 any invalid or incomplete input (fail closed).
"""

from __future__ import annotations

import csv
import io
import statistics
import sys
from pathlib import Path

HEADER = [
    "os", "host", "arm", "sample", "segments", "wave", "position",
    "size", "longest_ns", "p99_ns", "p999_ns", "cycle_ns",
    "processed", "found",
]
OSES = ("linux", "windows")
HOSTS = ("1", "2", "3")
ARMS = ("production", "production-fast", "mimalloc", "diagnostic",
        "diagnostic-fast")
DIAG_ARMS = ("diagnostic", "diagnostic-fast")
TIMED_ARMS = ("production", "production-fast", "mimalloc")
SEGMENTS = ("4", "16", "64")
WAVES = ("dense", "sparse")
POSITIONS = ("first", "last", "none")
SIZES = ("64", "1024")
SAMPLES = ("1", "2", "3")
MILLI = 1_000_000  # 1 ms in ns

GRID = tuple((s, w, p, z)
             for s in SEGMENTS for w in WAVES for p in POSITIONS for z in SIZES)


class Invalid(Exception):
    """Fail-closed derivation error (exit 1)."""


def usage(message: str) -> "None":
    print("usage error: %s" % message, file=sys.stderr)
    print("usage: t703_derive.py RAW_DIR OUTPUT_DIR [--check]",
          file=sys.stderr)
    raise SystemExit(2)


def expected_diag(segments: int, position: str) -> tuple[str, str]:
    """Observer contract: (processed, found) per examples/t703_ingress.rs."""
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
        if sample not in SAMPLES:
            raise Invalid("%s:%d: unknown sample %r" % (where, lineno, sample))
        if arm in DIAG_ARMS and sample != "1":
            raise Invalid("%s:%d: %s must be sample 1" % (where, lineno, arm))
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
        metrics = {
            name: parse_int(row[name], name, "%s:%d" % (where, lineno))
            for name in ("longest_ns", "p99_ns", "p999_ns", "cycle_ns")}
        if metrics["longest_ns"] <= 0:
            raise Invalid("%s:%d: longest_ns must be positive, got %d"
                          % (where, lineno, metrics["longest_ns"]))
        if not (0 <= metrics["p99_ns"] <= metrics["p999_ns"]
                <= metrics["longest_ns"] <= metrics["cycle_ns"]):
            raise Invalid("%s:%d: metric ordering violated (need "
                          "0<=p99<=p999<=longest<=cycle): %r"
                          % (where, lineno, metrics))
        processed, found = row["processed"], row["found"]
        if arm in DIAG_ARMS:
            exp_p, exp_f = expected_diag(segments, row["position"])
            if (processed, found) != (exp_p, exp_f):
                raise Invalid(
                    "%s:%d: diagnostic observers (%r, %r) != expected "
                    "(%r, %r)" % (where, lineno, processed, found, exp_p, exp_f))
        else:
            if processed != "" or found != "":
                raise Invalid(
                    "%s:%d: arm %s must report BLANK processed/found, got "
                    "(%r, %r)" % (where, lineno, arm, processed, found))
        identity = (arm, sample, row["segments"], row["wave"],
                    row["position"], row["size"])
        if identity in seen:
            raise Invalid("%s:%d: duplicate identity %r (even with differing "
                          "metrics)" % (where, lineno, identity))
        seen.add(identity)
        rows.append(row)
    # Completeness: every (arm, sample) x scenario present exactly once.
    expected_keys = set()
    for arm in ARMS:
        samples = ("1",) if arm in DIAG_ARMS else SAMPLES
        for sample in samples:
            for grid in GRID:
                expected_keys.add((arm, sample) + grid)
    actual_keys = set(
        (r["arm"], r["sample"], r["segments"], r["wave"], r["position"],
         r["size"]) for r in rows)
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


def check_problem(cells: list[dict[str, int]]) -> list[dict[str, int]]:
    """Preregistered problem: production max longest_ns strictly > 1 ms."""
    return [c for c in cells
            if c["arm"] == "production" and c["max_longest_ns"] > MILLI]


def aggregate(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    """Collapse timed rows to 216 OS/arm/cell rows.

    Three samples per arm per host file: each OS/arm/scenario pools
    3 host files x 3 samples = 9 measurements. longest_ns, p99_ns,
    p999_ns and cycle_ns are the median; max_longest_ns
    (worst sample) feeds the preregistered problem check.
    """
    cells: dict[tuple, list[dict[str, int]]] = {}
    for r in rows:
        if r["arm"] not in TIMED_ARMS:
            continue
        key = (r["os"], r["arm"], r["segments"], r["wave"],
               r["position"], r["size"])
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
        if med["longest_ns"] <= 0 or not (
                0 <= med["p99_ns"] <= med["p999_ns"]
                <= med["longest_ns"] <= med["cycle_ns"]):
            raise Invalid("cell %r: aggregated metric ordering violated: %r"
                          % (key, med))
        os_name, arm, seg, wave, pos, size = key
        out.append({"os": os_name, "arm": arm, "segments": seg,
                    "wave": wave, "position": pos, "size": size,
                    "max_longest_ns": max(p["longest_ns"] for p in pool),
                    **med})
    if len(out) != len(OSES) * len(TIMED_ARMS) * len(GRID):
        raise Invalid("aggregated %d cells, expected %d"
                      % (len(out), len(OSES) * len(TIMED_ARMS) * len(GRID)))
    return out


def render_summary(cells: list[dict[str, object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["os", "arm", "segments", "wave", "position", "size",
                     "longest_ns", "p99_ns", "p999_ns", "cycle_ns",
                     "max_longest_ns"])
    for c in cells:
        writer.writerow([c[k] for k in ("os", "arm", "segments", "wave",
                                        "position", "size", "longest_ns",
                                        "p99_ns", "p999_ns", "cycle_ns",
                                        "max_longest_ns")])
    return buffer.getvalue()


def render_tables(rows: list[dict[str, str]],
                  cells: list[dict[str, object]]) -> str:
    """Deterministic markdown: 216 aggregated OS/arm/cell rows + check."""
    out = ["# T703 ingress sweep — derived tables", "",
           "216 timed cells (2 OS x 3 timing arms x 36 scenarios); each "
           "cell pools 3 host files x 3 samples = 9 measurements. "
           "longest_ns/p99_ns/p999_ns/cycle_ns are the median "
           "of the pooled samples; max_longest_ns is the worst "
           "sample and feeds the problem check. ns.", ""]
    for arm in TIMED_ARMS:
        out.append("## arm `%s`" % arm)
        out.append("")
        for os_name in OSES:
            out.append("### os `%s`" % os_name)
            out.append("")
            out.append("| segments | wave | position | size | longest_ns "
                       "| p99_ns | p999_ns | cycle_ns | max_longest_ns |")
            out.append("|---|---|---|---|---|---|---|---|---|")
            for c in cells:
                if c["arm"] == arm and c["os"] == os_name:
                    out.append("| %s | %s | %s | %s | %d | %d | %d | %d | %d |"
                               % (c["segments"], c["wave"], c["position"],
                                  c["size"], c["longest_ns"], c["p99_ns"],
                                  c["p999_ns"], c["cycle_ns"],
                                  c["max_longest_ns"]))
            out.append("")
    problems = check_problem(cells)
    verdict = "PROBLEM" if problems else "OK"
    out.append("## preregistered problem check")
    out.append("")
    out.append("verdict: %s" % verdict)
    out.append("")
    out.append("production max_longest_ns strictly > %d ns on either OS: "
               "%d cell(s)" % (MILLI, len(problems)))
    for c in problems:
        out.append("- PROBLEM %s segments %s wave %s position %s size %s "
                   "max_longest_ns %d" % (c["os"], c["segments"], c["wave"],
                                          c["position"], c["size"],
                                          c["max_longest_ns"]))
    out.append("")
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
    problems = check_problem(cells)
    print("ok: %d cells from %d rows -> %s (verdict: %s)"
          % (len(cells), len(rows), output_dir,
             "PROBLEM" if problems else "OK"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
