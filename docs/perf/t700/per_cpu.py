"""Per-processor comparison of `large_handoff` before and after the staggered store.

usage: per_cpu.py REPORT [--check]
Rewrites the table between the `per-cpu` markers of REPORT from the two digests.
"""
import sys
from pathlib import Path

PERF = Path(__file__).resolve().parents[1]
BEGIN, END = "<!-- per-cpu begin -->", "<!-- per-cpu end -->"


def read(digest: Path):
    out, cpu = {}, None
    for line in digest.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            title = line[3:]
            cpu = title if title.startswith(("AMD", "Intel", "INTEL")) else None
            continue
        if cpu is None or not line.startswith("| large_handoff |"):
            continue
        cells = [c.strip() for c in line.split("|")[1:-1]]
        row = out.setdefault(cpu, {})
        if cells[1] in ("base", "head"):
            row[cells[1]] = cells[6]
        elif "ratio" not in row and "." in cells[1]:
            jobs = cells[1].split("<br>")
            row["jobs"] = sum("anchor failed" not in j for j in jobs)
            row["ratio"] = cells[2].split(" [")[0].split(" (")[0]
            row["mi"] = cells[3].split(" [")[0].split(" (")[0]
    return out


def render():
    old = read(PERF / "t670b" / "dense-large-huge" / "digest.md")
    new = read(PERF / "t700" / "linux" / "digest.md")
    assert new, "no processor sections"
    lines = [
        "| processor | old head/base (jobs) | staggered head/base (jobs) | staggered head/mi "
        "| user ms base → head, old | user ms base → head, staggered |",
        "|---|---|---|---|---|---|",
    ]
    for cpu in sorted(new, key=str.lower):
        n, o = new[cpu], old.get(cpu)
        before = f"{o['ratio']} ({o['jobs']})" if o else "not drawn"
        before_ms = f"{o['base']} → {o['head']}" if o else "not drawn"
        lines.append(
            f"| {cpu} | {before} | {n['ratio']} ({n['jobs']}) | {n['mi']} "
            f"| {before_ms} | {n['base']} → {n['head']} |"
        )
    return "\n".join(lines)


def main(argv):
    check = "--check" in argv
    report = Path(next(a for a in argv if a != "--check"))
    text = report.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    current, tail = rest.split(END, 1)
    table = f"\n{render()}\n"
    if check:
        assert current == table, f"{report}: per-processor table is stale"
    else:
        report.write_text(head + BEGIN + table + END + tail, encoding="utf-8", newline="\n")
    print("per cpu: " + ("PASS" if check else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
