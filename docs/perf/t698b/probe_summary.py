"""Summary of the P698 timing probe, derived from its two truncated job logs.

usage: probe_summary.py [--check]   (run from the repository root)
Writes docs/perf/t698b/probe_summary.csv and prints the table of the note.
"""
import csv
import io
import re
import sys
from pathlib import Path

ROOT = Path("docs/perf/t698b")
ROW = re.compile(r"^([a-z-]+) h(\d) (.*)$")
RESULT = re.compile(r"RESULT (\S+)\s+(\S+)\s+median_ns_per_block=\s*(\d+)")


def rows():
    out = []
    for run in ("before", "after"):
        cpu = {}
        for line in (ROOT / f"_raw_p698_probe_{run}.log").read_text(encoding="utf-8").splitlines():
            match = ROW.match(line)
            if not match:
                continue
            features, host, rest = match.groups()
            result = RESULT.search(rest)
            if result:
                out.append([run, features, host, cpu[features, host], *result.groups()])
            else:
                cpu[features, host] = rest.strip()
    assert len(out) == 192, len(out)
    return out


def table(data):
    def span(run, features, arm):
        values = [int(r[6]) for r in data if r[:2] == [run, features] and r[4:6] == [arm, "fill"]]
        assert len(values) == 3, (run, features, arm, values)
        return f"{min(values) / 1000:.1f}-{max(values) / 1000:.1f}"

    lines = ["| features | before | after | mimalloc (after run) |", "|---|---|---|---|"]
    for features in ("production", "production-fast"):
        lines.append(f"| `{features}` | {span('before', features, 'sefer')} | "
                     f"{span('after', features, 'sefer')} | {span('after', features, 'mimalloc')} |")
    return "\n".join(lines) + "\n"


def main(argv):
    data = rows()
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["run", "features", "host", "cpu", "arm", "phase", "median_ns_per_block"])
    writer.writerows(data)
    target = ROOT / "probe_summary.csv"
    if "--check" in argv:
        assert target.read_text(encoding="utf-8") == sheet.getvalue(), f"{target} is stale"
        note = Path("docs/perf/P698_ALIGNED_64K_WINDOWS.md").read_text(encoding="utf-8")
        assert table(data) in note, "the table in the note is stale"
        print("probe summary: PASS")
    else:
        target.write_text(sheet.getvalue(), encoding="utf-8", newline="\n")
        print(table(data))


if __name__ == "__main__":
    main(sys.argv[1:])
