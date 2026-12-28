"""T711: the hand-off with three store patterns, per processor class.

usage: per_cpu.py [--check]
Rewrites the table between the markers of T711_RESULTS.md from the digests.
"""
import sys
from pathlib import Path

PERF = Path(__file__).resolve().parents[1]
REPORT = PERF / "T711_RESULTS.md"
BEGIN, END = "<!-- per-cpu begin -->", "<!-- per-cpu end -->"
STUDIES = (("one line", "t670b/dense-large-huge"), ("64 sets", "t700/linux"), ("all sets", "t711/linux"))


def read(name):
    out, cpu = {}, None
    for line in (PERF / name / "digest.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            title = line[3:]
            cpu = title if title.upper().startswith(("AMD", "INTEL")) else None
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if cpu and len(cells) == 6 and cells[0] == "large_handoff" and "." in cells[1]:
            jobs = cells[1].split("<br>")
            valid = sum("anchor failed" not in j for j in jobs)
            out[cpu] = (cells[2].split(" ")[0], cells[3].split(" ")[0], valid)
    return out


def render():
    data = [read(name) for _, name in STUDIES]
    lines = ["| processor | " + " | ".join(f"{label}, `head/base` (jobs)" for label, _ in STUDIES)
             + " | all sets, `head/mi` |", "|---|" + "---:|" * (len(STUDIES) + 1)]
    for cpu in sorted(data[-1], key=str.lower):
        cells = [f"{d[cpu][0]} ({d[cpu][2]})" if cpu in d and d[cpu][2] else "no valid job" for d in data]
        last = data[-1][cpu]
        lines.append(f"| {cpu} | " + " | ".join(cells) + f" | {last[1] if last[2] else '-'} |")
    return "\n".join(lines)


def main(argv):
    text = REPORT.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    current, tail = rest.split(END, 1)
    table = f"\n{render()}\n"
    if "--check" in argv:
        assert current == table, "the per-processor table is stale"
    else:
        REPORT.write_text(head + BEGIN + table + END + tail, encoding="utf-8", newline="\n")
    print("t711 per cpu: " + ("PASS" if "--check" in argv else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
