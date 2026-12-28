"""T710: how long after a mimalloc launch the next launches stay slow.

usage: exposure.py [--check]
Rewrites the table between the markers of T710_RESULTS.md from the packed
records of the null series (head and base are the same build).
"""
import json
import math
import statistics
import sys
import tarfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "T710_RESULTS.md"
BEGIN, END = "<!-- exposure begin -->", "<!-- exposure end -->"
ARMS = ("base", "base_again", "head")


def gmean(values):
    return math.exp(sum(map(math.log, values)) / len(values))


def render():
    slow, where, ratio = defaultdict(list), defaultdict(lambda: defaultdict(int)), defaultdict(list)
    packs = sorted((HERE / "null").glob("*.tar.gz"))
    assert len(packs) == 10
    for pack in packs:
        with tarfile.open(pack) as tar:
            rows = [json.loads(x) for x in tar.extractfile("raw.jsonl").read().decode().splitlines()]
        for scenario in ("realloc_x1p25", "aligned_128"):
            mine = [r for r in rows if r["scenario"] == scenario]
            middle = statistics.median(r["ns_per_op"] for r in mine if r["arm"] != "mi")
            since = 0
            for r in mine:
                since = 0 if r["arm"] == "mi" else since + 1
                if since:
                    slow[scenario, since].append(r["ns_per_op"] / middle)
                    where[r["arm"]][since] += 1
            mean = {a: gmean([r["ns_per_op"] for r in mine if r["arm"] == a]) for a in ARMS}
            for a in ARMS[1:]:
                ratio[scenario, a].append(mean[a] / mean["base"])
    last = max(k[1] for k in slow)
    out = ["| launches since mimalloc | " + " | ".join(map(str, range(1, last + 1))) + " |",
           "|---|" + "---:|" * last]
    for scenario in ("realloc_x1p25", "aligned_128"):
        out.append(f"| `{scenario}`, time against the median | "
                   + " | ".join(f"{gmean(slow[scenario, k]):.2f}" for k in range(1, last + 1)) + " |")
    total = {a: sum(where[a].values()) for a in ARMS}
    for a in ARMS:
        out.append(f"| share of the launches of `{a}` | "
                   + " | ".join(f"{100 * where[a][k] / total[a]:.0f} %" for k in range(1, last + 1)) + " |")
    out += ["", "| scenario | `base_again` / `base` | `head` / `base` |", "|---|---:|---:|"]
    for scenario in ("realloc_x1p25", "aligned_128"):
        out.append(f"| `{scenario}` | {gmean(ratio[scenario, 'base_again']):.3f} "
                   f"| {gmean(ratio[scenario, 'head']):.3f} |")
    return "\n".join(out)


def main(argv):
    text = REPORT.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    current, tail = rest.split(END, 1)
    table = f"\n{render()}\n"
    if "--check" in argv:
        assert current == table, "the exposure table is stale"
    else:
        REPORT.write_text(head + BEGIN + table + END + tail, encoding="utf-8", newline="\n")
    print("t710 exposure: " + ("PASS" if "--check" in argv else "written"))


if __name__ == "__main__":
    main(sys.argv[1:])
