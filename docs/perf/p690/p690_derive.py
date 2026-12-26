"""P690: every ratio, interval and verdict of the preregistration from the raw
logs.

python -B -I -X utf8 docs/perf/p690/p690_derive.py --logs DIR --csv FILE \
    --md FILE [--check]
"""
import argparse
import importlib.util
import json
import math
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# For its Student-t geometric interval.
B = load("p690_p651", HERE.parent / "p651" / "p651_tools.py")

SHA = "3050d0f872f437d746850734fc39f55bdbd471eb"
REPS = 21
ARMS = ("fast", "mi")
STREAMS = tuple("four256t%d" % t for t in (0, 4, 8, 12, 16))
CELLS = STREAMS + ("one256", "one1024", "four256warm")
MIN_HOSTS = 3
LIMIT = 1.10


class Bad(Exception):
    pass


def cpu_class(name):
    return " ".join(re.sub(r"\b\d+-Core Processor\b|\(R\)|\(TM\)|CPU @.*", "", name).split())


def read_host(path):
    """One host log; raises `Bad` for a log that is no evidence."""
    head, runs, served = {}, {}, {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        part = line.split(" ", 4)
        if part[0] == "P690RUN":
            head["run"], head["attempt"], head["host"] = int(part[1]), part[2], int(part[3])
        elif part[0] == "P690CPU":
            head["cls"] = cpu_class(line[8:])
        elif part[0] == "P690THP":
            head["thp"] = line[8:]
        elif part[0] == "P690SRC":
            head["src"] = line[8:].strip()
        elif part[0] == "P690BIN":
            head.setdefault("bins", []).append((part[1], part[2]))
        elif part[0] == "P690" and len(part) == 5 and part[4].startswith("{"):
            rep, cell, arm, data = int(part[1]), part[2], part[3], json.loads(part[4])
            if "thread" in data:
                served.setdefault(cell, []).append((data["regions"], data["runs_carved"]))
            elif "wall_us" in data and rep > 0:
                if rep in runs.setdefault((cell, arm), {}):
                    raise Bad("repeat %d of %s %s twice" % (rep, cell, arm))
                runs[cell, arm][rep] = data
    if set(head) != {"run", "attempt", "host", "cls", "thp", "src", "bins"} or not head["cls"]:
        raise Bad("identity lines missing")
    if head["attempt"] != "1":
        raise Bad("a re-run attempt")
    if head["src"] != SHA:
        raise Bad("another commit: " + head["src"])
    for cell in CELLS:
        for arm in ARMS:
            if sorted(runs.get((cell, arm), {})) != list(range(1, REPS + 1)):
                raise Bad("%s %s does not hold %d repeats" % (cell, arm, REPS))
        if not served.get(cell) or not all(r > 0 and n > 0 for r, n in served[cell]):
            raise Bad("%s: a heap used no region (%s, THP %s)" % (cell, head["cls"], head["thp"]))
    head["runs"] = runs
    return head


def read_logs(folder):
    hosts, voids, first = [], [], {}
    for path in sorted(folder.glob("*.log")):
        try:
            h = read_host(path)
            if first.setdefault(h["run"], h["bins"]) != h["bins"]:
                raise Bad("other binaries than the first host of its run")
            if any((h["run"], h["host"]) == (x["run"], x["host"]) for x in hosts):
                raise Bad("host twice")
            hosts.append(h)
        except (Bad, ValueError, KeyError, IndexError) as e:
            voids.append("%s: %s" % (path.name, e))
    if len({h["run"] for h in hosts}) > 2:
        raise SystemExit("more than two batches")
    return hosts, voids


def ratio(h, cell, key):
    """Median of `fast` over median of `mi`."""
    def median(arm):
        return statistics.median(
            d["churn"][0] if key == "churn_us" else d[key] for d in h["runs"][cell, arm].values())
    return median("fast") / median("mi")


def geomean(values):
    return math.exp(sum(map(math.log, values)) / len(values))


def derive(logs):
    hosts, voids = read_logs(logs)
    classes = sorted({h["cls"] for h in hosts})
    judged = [c for c in classes if sum(h["cls"] == c for h in hosts) >= MIN_HOSTS]
    rows, above = [], []

    def add(cell, cls, metric, values, judge=False):
        point, low, high = B.T.geom_ci(values)
        fmt = "%.4f"
        few = len(values) < MIN_HOSTS
        result = ""
        if judge:
            result = "pass" if high <= LIMIT else "ABOVE"
            if high > LIMIT:
                above.append(cls)
        rows.append([cell, cls, metric, str(len(values)), fmt % point,
                     "" if few else fmt % low, "" if few else fmt % high,
                     str(LIMIT) if judge else "", result])

    for cls in ["all"] + classes if hosts else []:
        mine = [h for h in hosts if cls in ("all", h["cls"])]
        add("four256 (5 streams)", cls, "wall fast/mi",
            [geomean([ratio(h, c, "wall_us") for c in STREAMS]) for h in mine],
            judge=len(mine) >= MIN_HOSTS)
        for cell in CELLS:
            add(cell, cls, "wall fast/mi", [ratio(h, cell, "wall_us") for h in mine])
            add(cell, cls, "peak RSS fast/mi", [ratio(h, cell, "peak_mib") for h in mine])
        add("four256warm", cls, "churn fast/mi", [ratio(h, "four256warm", "churn_us") for h in mine])

    if len(hosts) < MIN_HOSTS or not judged:
        batches = len({h["run"] for h in hosts})
        word = "NEEDS SECOND BATCH" if batches < 2 else "UNDECIDED: too few hosts of one class"
    elif above:
        word = "ITEM 174 STAYS OPEN on Linux: above %.2f: %s" % (LIMIT, ", ".join(above))
    else:
        word = "CLOSES the Linux part of item 174"

    header = ["cell", "class", "metric", "hosts", "point", "low95", "high95", "limit", "result"]
    csv = "".join(",".join(row) + "\n" for row in [header] + rows)
    md = ["# P690 digest (GENERATED by p690/p690_derive.py)", "", "## Verdict: " + word, "",
          "- commit %s; valid hosts: %d, batches: %d" % (SHA, len(hosts), len({h["run"] for h in hosts}))]
    md += ["- void: " + v for v in voids]
    md += ["- run %d host %d: %s; THP %s" % (h["run"], h["host"], h["cls"], h["thp"]) for h in hosts]
    md += ["", "Ratios: geometric mean over hosts, 95 % t interval over hosts.", "",
           "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(row) + " |" for row in rows]
    return csv, "\n".join(md) + "\n"


def main():
    ap = argparse.ArgumentParser()
    for name in ("--logs", "--csv", "--md"):
        ap.add_argument(name, required=True, type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    outputs = list(zip((a.csv, a.md), derive(a.logs)))
    if a.check:
        ok = all(p.is_file() and p.read_bytes() == t.encode("utf-8") for p, t in outputs)
        print("p690 --check: " + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1
    for path, text in outputs:
        path.write_text(text, encoding="utf-8", newline="\n")
    print(outputs[1][1].split("\n")[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
