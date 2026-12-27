"""P688: medians of the probe log and the verdict of the preregistered rule."""
import json
import statistics
import sys

rows = {}
served = {}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    part = line.split(" ", 4)
    if len(part) != 5 or part[0] != "P688" or not part[4].startswith("{"):
        continue
    rep, cell, build, data = int(part[1]), part[2], part[3], json.loads(part[4])
    if "thread" in data:
        served.setdefault((cell, build), []).append((data["regions"], data["runs_carved"]))
    elif "churn" in data and rep > 0:
        rows.setdefault((cell, build), []).append(data)

VALUES = {
    "churn faults": lambda d: d["churn"][3],
    "all faults": lambda d: sum(d[p][3] for p in ("fill", "warm", "churn", "drain")),
    "peak MiB": lambda d: d["peak_mib"],
    "peak commit MiB": lambda d: d["peak_commit_mib"],
    "churn us": lambda d: d["churn"][0],
    "wall us": lambda d: d["wall_us"],
}

print("| cell | build | " + " | ".join(VALUES) + " |")
print("|---|---|" + "--:|" * len(VALUES))
median = {}
for (cell, build), runs in rows.items():
    cells = []
    for name, value in VALUES.items():
        all_values = [value(d) for d in runs]
        mid = statistics.median(all_values)
        median[cell, build, name] = mid
        shown = " ".join(str(v) for v in all_values)
        cells.append(f"{mid} ({shown})")
    print(f"| {cell} | {build} | " + " | ".join(cells) + " |")

print()
print("Regions per heap (regions, runs carved):")
for (cell, build), heaps in served.items():
    print(f"- {cell} {build}: {heaps}")

CELLS = ("four256", "four256t8", "one256")
complete = all(len(rows.get((c, b), [])) == 3 for c in CELLS for b in ("base", "head", "mi"))
activated = all(
    served.get((c, "headdiag")) and all(r > 0 and n > 0 for r, n in served[c, "headdiag"])
    and served.get((c, "basediag")) and all(r == 0 for r, _ in served[c, "basediag"])
    for c in CELLS
)
if not (complete and activated):
    sys.exit(f"INVALID: complete={complete} regions_as_expected={activated}")
four = median["four256", "head", "churn faults"]
one = median["one256", "head", "churn faults"]
if four > 250_000:
    verdict = "STOP"
elif four <= 200_000 and one <= 70_000:
    verdict = "CONTINUE"
else:
    verdict = "COORDINATOR DECIDES"
print(f"\nVerdict: {verdict} (four256 {four}, one256 {one})")
