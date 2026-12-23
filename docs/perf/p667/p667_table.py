#!/usr/bin/env python3
"""P667: `wild` profile by group, ms per launch (one sample is about 1 ms).

  p667_table.py            print the table
  p667_table.py --write    also write ../P667_WILD_PROFILE_summary.csv
"""
import csv, gzip, io, json, pathlib, re, sys

HERE = pathlib.Path(__file__).parent
ARMS = {"prod": "production-fast", "fast": "+ deep-magazine", "mi": "mimalloc"}
GROUPS = (
    ("kernel", None),
    ("exchange", re.compile(r"refill_magazine|free_magazine_park|MoveSmall|memcpy")),
    ("free", re.compile(r"dealloc|Run::free|mi_free")),
    ("allocate", re.compile(r"::alloc\b|::alloc<|::burst<|mi_malloc|_mi_page_malloc")),
)


def read(run, name):
    with gzip.open(HERE / run / (name + ".gz")) as f:
        return io.TextIOWrapper(f, encoding="utf-8").read()


def group(mode, function):
    if mode != "user":
        return "kernel"
    return next((g for g, rx in GROUPS[1:] if rx.search(function)), "rest")


rows = []
for run in sorted(p.name for p in HERE.iterdir() if p.is_dir()):
    cpu = next(v for k, v in json.loads(read(run, "census_etw.json")).items()
               if "cpu" in k.lower() and isinstance(v, str)).strip()
    launches = {r["arm"]: int(r["launches"]) for r in csv.DictReader(io.StringIO(read(run, "profile_totals.csv")))}
    total = {}
    for r in csv.DictReader(io.StringIO(read(run, "profile_functions.csv"))):
        key = (r["arm"], group(r["mode"], r["function"]))
        total[key] = total.get(key, 0) + int(r["samples"])
    for arm, label in ARMS.items():
        ms = {g: total.get((arm, g), 0) / launches[arm] for g in ("allocate", "free", "exchange", "kernel", "rest")}
        rows.append({"run": run, "cpu": cpu, "arm": label, "launches": launches[arm],
                     **{g: f"{v:.1f}" for g, v in ms.items()}, "all": f"{sum(ms.values()):.1f}"})
head = list(rows[0])
print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
for r in rows:
    print("| " + " | ".join(str(r[h]) for h in head) + " |")
if "--write" in sys.argv:
    with open(HERE.parent / "P667_WILD_PROFILE_summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, head, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
