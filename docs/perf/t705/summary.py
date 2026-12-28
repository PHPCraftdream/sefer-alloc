"""Tables of the T705 report, derived from the verdict output and the raw rows.

usage: summary.py [--check]
Writes summary.csv and the tables between the markers of T705_RESULTS.md.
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
REPORT = HERE.parent / "T705_RESULTS.md"
BEGIN, END = "<!-- tables begin -->", "<!-- tables end -->"
GATES = ("absolute", "growth", "total", "control_growth", "control_total", "reservation")


def strata():
    out, group = [], None
    for line in (HERE / "verdict.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("os="):
            group = dict(part.split("=") for part in line.split())
            out.append(group)
            continue
        match = re.match(r"(\w+) n=\d+ \w+=(\S+) limit=\S+ (PASS|FAIL)$", line)
        if match and match.group(1) in GATES:
            group[match.group(1)] = (Fraction(match.group(2)), match.group(3))
    assert len(out) == 18 and all(set(GATES) <= set(g) for g in out)
    return out


def cells():
    out = defaultdict(list)
    files = sorted((HERE / "raw").glob("*.csv.gz"))
    assert len(files) == 6
    for path in files:
        rows = csv.DictReader(io.StringIO(gzip.decompress(path.read_bytes()).decode()))
        for r in rows:
            key = (r["os"], r["host"], r["size"], r["position"], r["wave"], r["touched"],
                   int(r["segments"]), r["arm"])
            out[key].append(int(r["longest_ns"]))
    return out


def shown(gate, value, verdict):
    if gate == "absolute":
        text = f"{float(value) / 1e6:.3f}"
    elif gate == "reservation":
        text = str(value)
    else:
        text = f"{float(value):.3f}"
    return text if verdict == "PASS" else f"**{text}**"


def render():
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["os", "size", "position", "gate", "value", "verdict"])
    lines = [
        "| os | size | position | longest, ms | growth | total | control growth "
        "| control total | extra segments |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for g in strata():
        for gate in GATES:
            value, verdict = g[gate]
            writer.writerow([g["os"], g["size"], g["position"], gate, f"{float(value):.4f}", verdict])
        lines.append(f"| {g['os']} | {g['size']} | {g['position']} | "
                     + " | ".join(shown(gate, *g[gate]) for gate in GATES) + " |")
    data = cells()
    lines += ["", "Cells whose median longest call exceeds 1 ms:", "",
              "| os | host | size | position | wave | touch | segments | bounded, ms "
              "| production, ms |", "|---|---:|---:|---|---|---|---:|---:|---:|"]
    over = 0
    for key in sorted(data):
        if key[-1] != "bounded-clean" or median(data[key]) <= 1_000_000:
            continue
        over += 1
        base = median(data[key[:-1] + ("production",)])
        lines.append("| " + " | ".join(map(str, key[:-1]))
                     + f" | {median(data[key]) / 1e6:.3f} | {base / 1e6:.3f} |")
    assert over, "no cell over the limit, yet the verdict is FAIL"
    return "\n".join(lines), sheet.getvalue()


def main(argv):
    tables, sheet = render()
    text = REPORT.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    current, tail = rest.split(END, 1)
    numbers = HERE / "summary.csv"
    if "--check" in argv:
        assert current == f"\n{tables}\n", "report tables are stale"
        assert numbers.read_text(encoding="utf-8") == sheet, "summary.csv is stale"
    else:
        REPORT.write_text(f"{head}{BEGIN}\n{tables}\n{END}{tail}", encoding="utf-8", newline="\n")
        numbers.write_text(sheet, encoding="utf-8", newline="\n")
    print("t705 summary: " + ("PASS" if "--check" in argv else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
