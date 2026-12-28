"""Tables of the T715 report, derived from the verdict outputs and the raw rows.

usage: summary.py [--check]
Writes summary.csv and the tables between the markers of T715_RESULTS.md, one
block per run directory (run1, run2).
"""
import csv
import gzip
import io
import re
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "T715_RESULTS.md"
GATES = ("absolute", "growth", "total", "control_growth", "control_total", "reservation")
KEY = ("os", "regime", "touch")


def strata(run):
    out, group = [], None
    for line in (HERE / run / "verdict.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("os="):
            group = dict(part.split("=") for part in line.split())
            out.append(group)
            continue
        match = re.match(r"(\w+) n=\d+ \w+=(\S+) limit=\S+ (PASS|FAIL)$", line)
        if match and match.group(1) in GATES:
            group[match.group(1)] = (Fraction(match.group(2)), match.group(3))
    assert len(out) == 8 and all(set(GATES) <= set(g) for g in out)
    return out


def cells(run):
    """Median longest call per os, regime, touch, segments, arm and host, in ns."""
    values = defaultdict(list)
    files = sorted((HERE / run).glob("*.csv.gz"))
    assert len(files) == 6
    for path in files:
        for r in csv.DictReader(io.StringIO(gzip.decompress(path.read_bytes()).decode())):
            key = tuple(r[k] for k in KEY) + (int(r["segments"]), r["arm"], r["host"])
            values[key].append(int(r["longest_ns"]))
    assert all(len(v) == 6 for v in values.values())
    return {key: median(v) for key, v in values.items()}


def shown(gate, value, verdict):
    if gate == "absolute":
        text = f"{float(value) / 1e6:.3f}"
    elif gate == "reservation":
        text = str(value)
    else:
        text = f"{float(value):.3f}"
    return text if verdict == "PASS" else f"**{text}**"


def render(run, writer):
    lines = ["| os | regime | touch | longest, ms | growth | total | control growth "
             "| control total | extra segments |", "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for g in strata(run):
        for gate in GATES:
            value, verdict = g[gate]
            writer.writerow([run, *(g[k] for k in KEY), gate, f"{float(value):.4f}", verdict])
        lines.append("| " + " | ".join(g[k] for k in KEY) + " | "
                     + " | ".join(shown(gate, *g[gate]) for gate in GATES) + " |")
    data = cells(run)
    lines += ["", "Longest call, worst host median in ms:", "",
              "| os | regime | touch | segments | bounded | `production-fast` |",
              "|---|---|---|---:|---:|---:|"]
    for key in sorted({k[:4] for k in data}):
        pair = [max(data[key + (arm, host)] for host in "123") / 1e6
                for arm in ("bounded-clean", "production")]
        lines.append(f"| {' | '.join(map(str, key))} | {pair[0]:.3f} | {pair[1]:.2f} |")
    return "\n".join(lines)


def main(argv):
    text = REPORT.read_text(encoding="utf-8")
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["run", *KEY, "gate", "value", "verdict"])
    for run in ("run1", "run2"):
        begin, end = f"<!-- {run} begin -->", f"<!-- {run} end -->"
        head, rest = text.split(begin, 1)
        _, tail = rest.split(end, 1)
        text = f"{head}{begin}\n{render(run, writer)}\n{end}{tail}"
    numbers = HERE / "summary.csv"
    if "--check" in argv:
        assert REPORT.read_text(encoding="utf-8") == text, "report tables are stale"
        assert numbers.read_text(encoding="utf-8") == sheet.getvalue(), "summary.csv is stale"
    else:
        REPORT.write_text(text, encoding="utf-8", newline="\n")
        numbers.write_text(sheet.getvalue(), encoding="utf-8", newline="\n")
    print("t715 summary: " + ("PASS" if "--check" in argv else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
