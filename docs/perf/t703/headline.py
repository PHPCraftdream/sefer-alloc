"""Headline table of T703: `production` against mimalloc, from results/summary.csv.

usage: headline.py [--check]
Appends (or compares) the table at the end of docs/perf/T703_RESULTS.md.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "T703_RESULTS.md"
MARK = "\n| os | segments |"


def table():
    with open(HERE / "results" / "summary.csv", encoding="utf-8", newline="") as fh:
        rows = {(r["os"], int(r["segments"]), r["wave"], r["position"], r["size"], r["arm"]): r
                for r in csv.DictReader(fh)}
    out = ["| os | segments | wave | production longest, ms | mimalloc longest, ms | whole cycle, production / mimalloc |",
           "|---|---:|---|---:|---:|---:|"]
    for os_ in ("linux", "windows"):
        for segments in (4, 16, 64):
            for wave in ("dense", "sparse"):
                # Absent class, 64 B: every notified segment is visited.
                p = rows[os_, segments, wave, "none", "64", "production"]
                m = rows[os_, segments, wave, "none", "64", "mimalloc"]
                out.append("| %s | %d | %s | %.2f | %.3f | %.2f |" % (
                    os_, segments, wave, int(p["longest_ns"]) / 1e6, int(m["longest_ns"]) / 1e6,
                    int(p["cycle_ns"]) / int(m["cycle_ns"])))
    return "\n".join(out) + "\n"


def main(argv):
    text = REPORT.read_text(encoding="utf-8")
    head = text.split(MARK)[0].rstrip("\n")
    want = head + "\n\n" + table()
    if "--check" in argv:
        assert text == want, "T703_RESULTS.md is stale"
        print("t703 headline: PASS")
        return
    REPORT.write_text(want, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
