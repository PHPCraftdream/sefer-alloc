"""Headline table of T704 from results/summary.csv: written blocks, class absent.

usage: headline.py [--check]
Appends (or compares) the table at the end of docs/perf/T704_RESULTS.md.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "T704_RESULTS.md"
MARK = "\n| os | segments |"


def table():
    with open(HERE / "results" / "summary.csv", encoding="utf-8", newline="") as fh:
        rows = {(r["os"], int(r["segments"]), r["wave"], r["position"], r["size"], r["touched"], r["arm"]): r
                for r in csv.DictReader(fh)}
    out = ["| os | segments | wave | longest, ms: production | bounded | mimalloc | whole cycle, bounded / production |",
           "|---|---:|---|---:|---:|---:|---:|"]
    for os_ in ("linux", "windows"):
        for segments in (4, 16, 64):
            for wave in ("dense", "sparse"):
                key = (os_, segments, wave, "none", "64", "touched")
                p, b, m = (rows[key + (arm,)] for arm in ("production", "bounded-clean", "mimalloc"))
                out.append("| %s | %d | %s | %.2f | %.3f | %.3f | %.2f |" % (
                    os_, segments, wave, int(p["longest_ns"]) / 1e6, int(b["longest_ns"]) / 1e6,
                    int(m["longest_ns"]) / 1e6, int(b["cycle_ns"]) / int(p["cycle_ns"])))
    return "\n".join(out) + "\n"


def main(argv):
    text = REPORT.read_text(encoding="utf-8")
    want = text.split(MARK)[0].rstrip("\n") + "\n\n" + table()
    if "--check" in argv:
        assert text == want, "T704_RESULTS.md is stale"
        print("t704 headline: PASS")
        return
    REPORT.write_text(want, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
