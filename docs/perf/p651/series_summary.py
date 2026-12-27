"""Verdict and ratio summary of several packed P651 series, derived from their digests.

usage: series_summary.py OUT_STEM SERIES_DIR... [--check]
Writes OUT_STEM_summary.csv and the tables at the end of OUT_STEM_RESULTS.md
(the text above the first table is written by hand); --check compares instead.
"""
import csv
import io
import re
import sys
from pathlib import Path

RATIO = re.compile(r"^([0-9.]+) \[([0-9.]+); ([0-9.]+)\]")


def read(series: Path):
    lines = (series / "digest.md").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("## Verdict:"))
    pool = next(i for i, l in enumerate(lines) if l.startswith("## All CPU classes"))
    overall = lines[start].split(":", 1)[1].strip()
    verdicts = [l[2:] for l in lines[start + 1 : pool] if l.startswith("- ")]
    header = next(i for i in range(pool, len(lines)) if lines[i].startswith("| scenario |"))
    columns = [c.strip() for c in lines[header].split("|")[1:-1]]
    ratios = []
    for line in lines[header + 2 :]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.split("|")[1:-1]]
        for name, cell in zip(columns, cells):
            match = RATIO.match(cell)
            if name in ("head/base pooled", "head/mi pooled") and match:
                ratios.append((cells[0], name, *match.groups()))
    assert ratios, f"{series}: no pooled ratios"
    return overall, verdicts, ratios


def render(dirs):
    table = io.StringIO()
    sheet = io.StringIO()
    writer = csv.writer(sheet, lineterminator="\n")
    writer.writerow(["series", "scenario", "ratio", "value", "low", "high", "series_verdict"])
    table.write("| series | verdict | per CPU class |\n|---|---|---|\n")
    detail = io.StringIO()
    detail.write("| series | scenario | ratio | pooled (descriptive) |\n|---|---|---|---|\n")
    names = [series.name for series in dirs]
    for series in dirs:
        overall, verdicts, ratios = read(series)
        # Two studies may both have a `windows` series: name them by parent too.
        name = series.name
        if names.count(name) > 1:
            name = f"{series.parent.name}/{name}"
        table.write(f"| `{name}` | {overall} | {'<br>'.join(verdicts)} |\n")
        for scenario, ratio, value, low, high in ratios:
            writer.writerow([name, scenario, ratio, value, low, high, overall])
            detail.write(f"| `{name}` | {scenario} | {ratio[:-7]} | {value} [{low}; {high}] |\n")
    return table.getvalue() + "\n" + detail.getvalue(), sheet.getvalue()


def main(argv):
    check = "--check" in argv
    args = [a for a in argv if a != "--check"]
    stem, dirs = args[0], [Path(a) for a in args[1:]]
    tables, sheet = render(dirs)
    report = Path(stem + "_RESULTS.md")
    numbers = Path(stem + "_summary.csv")
    if check:
        assert numbers.read_text(encoding="utf-8") == sheet, f"{numbers} is stale"
        assert report.read_text(encoding="utf-8").endswith(tables), f"{report} is stale"
    else:
        numbers.write_text(sheet, encoding="utf-8", newline="\n")
        head = report.read_text(encoding="utf-8").split("\n| series |")[0].rstrip()
        report.write_text(head + "\n\n" + tables, encoding="utf-8", newline="\n")
    print("series summary: " + ("PASS" if check else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
