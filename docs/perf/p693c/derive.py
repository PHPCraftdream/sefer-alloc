"""P693C medians and ratios from the per-sample CSV files of the three hosts.

usage: derive.py LOG_DIR [--check]
Writes docs/perf/P693C_RESULTS_summary.csv and prints the Markdown table;
--check compares the CSV instead of writing it.
"""
import csv
import io
import statistics
import sys
from pathlib import Path

ARMS = ["production", "production-thp", "mi"]
CELLS = ["short", "churn"]
METRICS = ["wall_ns", "work_ns", "peak_rss_kib", "minor_faults"]
RATIOS = [("production-thp", "production"), ("production", "mi"), ("production-thp", "mi")]


def main(argv):
    logs = Path(argv[0])
    out = Path(__file__).resolve().parents[1] / "P693C_RESULTS_summary.csv"
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["host", "cell", "metric"] + ARMS + [f"{a}/{b}" for a, b in RATIOS])
    for host in (1, 2, 3):
        with open(logs / f"Linux-{host}.csv", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        for cell in CELLS:
            for metric in METRICS:
                med = {}
                for arm in ARMS:
                    values = [int(r[metric]) for r in rows if r["arm"] == arm and r["cell"] == cell]
                    assert len(values) == 27, f"host {host} {arm} {cell}: {len(values)} samples"
                    med[arm] = statistics.median(values)
                ratios = [f"{med[a] / med[b]:.3f}" if med[b] else "" for a, b in RATIOS]
                writer.writerow([host, cell, metric] + [f"{med[a]:g}" for a in ARMS] + ratios)
    text = sheet.getvalue()
    if "--check" in argv:
        assert out.read_text(encoding="utf-8") == text, f"{out} is stale"
        print("p693c: PASS")
        return
    out.write_text(text, encoding="utf-8", newline="\n")
    table = list(csv.reader(io.StringIO(text)))
    print("| " + " | ".join(table[0]) + " |")
    print("|" + "---|" * len(table[0]))
    for row in table[1:]:
        print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main(sys.argv[1:])
