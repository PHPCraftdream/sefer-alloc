#!/usr/bin/env python3
"""T723 tables (docs/perf/T723_PREREG.md).
usage: t723_derive.py RAW_DIR [--csv FILE] [--check REPORT] | --selftest
RAW_DIR: ir.csv (features,arm,case,align,ir_per_pair) and <system>-<host>.jsonl[.gz],
one probe line per case and round plus "features", "exe" and "run"."""
import csv
import gzip
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

FEATURES = ("production", "production-fast", "production-max")
CONTROL, LOSS, MIN_HOSTS = (0.97, 1.03), 1.03, 3


def ir_table(rows):
    d = defaultdict(dict)
    for r in rows:
        d[int(r["align"]), int(r["case"].split("_")[0]), r["case"]][r["features"], r["arm"]] = float(r["ir_per_pair"])
    out = ["| size | align | " + " | ".join(FEATURES) + " |", "|---:|---:|" + "---|" * len(FEATURES)]
    for (align, size, _), v in sorted(d.items(), key=lambda x: (x[0][0] > 16, x[0])):
        line = "| %d | %d | " % (size, align) + " | ".join("%.0f → %.0f" % (v[f, "base"], v[f, "new"]) for f in FEATURES) + " |"
        if line not in out:
            out.append(line)
    return "\n".join(out)


def time_cells(rows):
    """rows: probe lines with system, host, features, exe, run."""
    runs = defaultdict(list)
    for r in rows:
        for field in ("base", "aligned"):
            runs[r["features"], r["system"], r["case"], field, r["host"], r["exe"], r["run"]].append(r[field])
    hosts = defaultdict(lambda: defaultdict(list))
    for (f, s, c, field, h, exe, _), v in runs.items():
        hosts[f, s, c, field][h, exe].append(statistics.median(v))
    out = []
    for key, v in sorted(hosts.items()):
        med = {k: statistics.median(x) for k, x in v.items()}
        ids = sorted({h for h, _ in med})
        ok = [h for h in ids if CONTROL[0] <= med[h, "again"] / med[h, "old"] <= CONTROL[1]]
        ratios = [med[h, "new"] / med[h, "old"] for h in ok]
        point = math.exp(statistics.fmean(map(math.log, ratios))) if len(ok) >= MIN_HOSTS else None
        if point is None:
            word = "OPEN"
        elif key[3] == "aligned":
            word = "HOLDS" if point < 1 else "BROKEN"
        else:
            word = "HOLDS" if point <= LOSS else "BROKEN"
        out.append((*key, len(ok), len(ids), point, statistics.median(med[h, "old"] for h in ids),
                    statistics.median(med[h, "new"] for h in ids), word))
    return out


def time_table(cells):
    out = ["| build | system | case | alignment | hosts | new / old | old, ns | new, ns | result |", "|---|---|---|---|---:|---:|---:|---:|---|"]
    for f, s, c, field, n, of, p, old, new, word in cells:
        out.append("| %s | %s | %s | %s | %d of %d | %s | %.2f | %.2f | %s |" % (
            f, s, c, "16" if field == "base" else "larger", n, of, "%.3f" % p if p else "-", old, new, word))
    return "\n".join(out)


def outcome(cells):
    words = [c[-1] for c in cells]
    return "%d cells: %s" % (len(words), ", ".join("%s %d" % (w, words.count(w)) for w in ("HOLDS", "BROKEN", "OPEN")))


def selftest():
    def rows(new16, new64, again=1.0):
        return [dict(features="production", system="linux", case="c", host=h, exe=e, run=i, base=4 * a, aligned=6 * b)
                for h in range(4) for e, a, b in (("old", 1, 1), ("new", new16, new64), ("again", again, again)) for i in range(3)]
    word = lambda *a: {c[3]: c[-1] for c in time_cells(rows(*a))}
    assert word(1.0, 0.9) == {"base": "HOLDS", "aligned": "HOLDS"}
    assert word(1.05, 1.0) == {"base": "BROKEN", "aligned": "BROKEN"}
    assert word(1.0, 0.9, 1.05) == {"base": "OPEN", "aligned": "OPEN"}
    ir = [dict(features=f, arm=a, case="64_a64_live1", align="64", ir_per_pair=v) for f in FEATURES for a, v in (("base", "132"), ("new", "113"))]
    assert "| 64 | 64 | 132 → 113 |" in ir_table(ir)
    print("t723_derive selftest: ok")


def main(argv):
    if argv == ["--selftest"]:
        return selftest()
    raw = Path(argv[0])
    with open(raw / "ir.csv", encoding="utf-8") as h:
        ir = ir_table(csv.DictReader(h))
    rows = []
    for f in sorted(raw.glob("*.jsonl*")):
        system, host = f.name.split(".")[0].rsplit("-", 1)
        data = f.read_bytes()
        for line in (gzip.decompress(data) if f.suffix == ".gz" else data).decode("utf-8").splitlines():
            rows.append(dict(json.loads(line), system=system, host=int(host)))
    cells = time_cells(rows)
    parts = [ir, time_table(cells), outcome(cells)]
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n\n".join(parts))
    if "--csv" in argv:
        with open(argv[argv.index("--csv") + 1], "w", newline="", encoding="utf-8") as h:
            w = csv.writer(h, lineterminator="\n")
            w.writerow("features system case field valid_hosts hosts new_over_old old_ns new_ns result".split())
            w.writerows(cells)
    if "--check" in argv:
        text = Path(argv[argv.index("--check") + 1]).read_text(encoding="utf-8")
        assert all(p in text for p in parts), "the report differs from the data"


if __name__ == "__main__":
    main(sys.argv[1:])
