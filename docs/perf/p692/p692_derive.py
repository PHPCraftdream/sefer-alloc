"""P692: every ratio, interval and verdict of the preregistration, from the raw
logs of the multi-thread probe and the packed records of the P651 pair run.

python -B -I -X utf8 docs/perf/p692/p692_derive.py --logs DIR --pair DIR \
    --csv FILE --md FILE [--check]

The third trial (P693) reads its records with `--series P693 --drain-blocks`.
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
P651 = HERE.parent / "p651"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = load("p692_p651", P651 / "p651_tools.py")
R = load("p692_p651_report", P651 / "p651_report.py")

REPS = 21
ARMS = ("base", "head", "mi")
STREAMS = tuple("four256t%d" % t for t in (0, 4, 8, 12, 16))
ONE = ("one256", "one1024")
CELLS = STREAMS + ONE + ("four256warm",)
MIN_HOSTS = 3
# Must be served by regions in the P651 diagnostic build of the head.
REGIONS = "large_dense"
PHASES = ("fill", "warm", "churn", "drain")
DRAIN_LIMIT_US = 1000
# Tag of the probe's log lines.
SERIES = "P692"


class Bad(Exception):
    pass


def cpu_class(name):
    return " ".join(re.sub(r"\b\d+-Core Processor\b|\(R\)|\(TM\)", "", name).split())


def read_host(path):
    """One host log; raises `Bad` for a log that is no evidence."""
    head, runs, served, calls = {}, {}, {}, {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        part = line.split(" ", 4)
        if part[0] == SERIES + "RUN":
            head["run"], head["attempt"], head["host"] = int(part[1]), part[2], int(part[3])
        elif part[0] == SERIES + "CPU":
            head["cls"] = cpu_class(line[8:])
        elif part[0] == SERIES + "SRC":
            head["src"] = line[8:]
        elif part[0] == SERIES + "BIN":
            head.setdefault("bins", []).append((part[1], part[2]))
        elif part[0] == SERIES and len(part) == 5 and part[4].startswith("{"):
            rep, cell, arm, data = int(part[1]), part[2], part[3], json.loads(part[4])
            if "thread" in data:
                served.setdefault((cell, arm), []).append((data["regions"], data["runs_carved"]))
            elif "win_decommit" in data and rep == 0:
                calls[cell, arm] = data
            elif "wall_us" in data and rep > 0:
                if rep in runs.setdefault((cell, arm), {}):
                    raise Bad("repeat %d of %s %s twice" % (rep, cell, arm))
                runs[cell, arm][rep] = data
    if set(head) != {"run", "attempt", "host", "cls", "src", "bins"} or not head["cls"]:
        raise Bad("identity lines missing")
    if head["attempt"] != "1":
        raise Bad("a re-run attempt")
    for cell in CELLS:
        for arm in ARMS:
            if sorted(runs.get((cell, arm), {})) != list(range(1, REPS + 1)):
                raise Bad("%s %s does not hold %d repeats" % (cell, arm, REPS))
        with_regions, without = served.get((cell, "headdiag")), served.get((cell, "basediag"))
        if not with_regions or not all(r > 0 and n > 0 for r, n in with_regions):
            raise Bad("%s: a head heap used no region" % cell)
        if not without or any(r for r, _ in without):
            raise Bad("%s: the base has a region, or no record" % cell)
    head["runs"], head["calls"] = runs, calls
    return head


def read_logs(folder):
    hosts, voids, first = [], [], {}
    for path in sorted(folder.glob("*.log")):
        try:
            h = read_host(path)
            identity = (h["src"], h["bins"])
            if first.setdefault(h["run"], identity) != identity:
                raise Bad("other sources or binaries than the first host of its run")
            if first and h["src"] != next(iter(first.values()))[0]:
                raise Bad("other sources than the first batch")
            if any((h["run"], h["host"]) == (x["run"], x["host"]) for x in hosts):
                raise Bad("host twice")
            hosts.append(h)
        except (Bad, ValueError, KeyError, IndexError) as e:
            voids.append("%s: %s" % (path.name, e))
    if len({h["run"] for h in hosts}) > 2:
        raise SystemExit("more than two batches")
    return hosts, voids


def median(h, cell, arm, key):
    values = [d["churn"][0] if key == "churn_us" else d[key] for d in h["runs"][cell, arm].values()]
    return statistics.median(values)


def ratio(h, cell, key, num="head", den="base"):
    return median(h, cell, num, key) / median(h, cell, den, key)


def geomean(values):
    return math.exp(sum(map(math.log, values)) / len(values))


def interval(values):
    """(point, low, high, hosts); the bounds are None below `MIN_HOSTS`."""
    point, low, high = B.T.geom_ci(values)
    if len(values) < MIN_HOSTS:
        low = high = None
    return point, low, high, len(values)


class Table:
    def __init__(self):
        self.rows = []

    def add(self, rule, cell, cls, metric, ci, limit="", ok=""):
        point, low, high, n = ci
        fmt = lambda v: "" if v is None else "%.4f" % v
        self.rows.append([str(rule), cell, cls, metric, str(n), fmt(point), fmt(low), fmt(high),
                          str(limit), {True: "pass", False: "FAIL", "": ""}[ok]])


def phase_split(hosts, table):
    """Time and faults of each phase; decides nothing."""
    for cell in CELLS:
        for cls in ["all"] + sorted({h["cls"] for h in hosts}):
            mine = [h for h in hosts if cls in ("all", h["cls"])]
            for at, phase in enumerate(PHASES):
                def med(h, arm, field):
                    return statistics.median(d[phase][field] for d in h["runs"][cell, arm].values())
                for den in ("base", "mi"):
                    values = [med(h, "head", 0) / max(med(h, den, 0), 1) for h in mine]
                    if all(values):
                        table.add("phase", cell, cls, "%s us head/%s" % (phase, den), interval(values))
            if cls == "all":
                for at, phase in enumerate(PHASES):
                    for arm in ARMS:
                        faults = statistics.median(
                            statistics.median(d[phase][3] for d in h["runs"][cell, arm].values()) for h in mine)
                        table.add("phase", cell, cls, "%s faults %s (count)" % (phase, arm),
                                  (faults, None, None, len(mine)))


def os_calls(hosts, table):
    """Calls of one diagnostic run, median over hosts; decides nothing."""
    for cell in CELLS:
        for arm in ("basediag", "headdiag"):
            mine = [h["calls"][cell, arm] for h in hosts if (cell, arm) in h["calls"]]
            for key in ("win_decommit", "win_reserve", "win_release"):
                if mine:
                    table.add("info", cell, "all", "%s %s (calls)" % (key, arm),
                              (statistics.median(d[key] for d in mine), None, None, len(mine)))


def drain_longest(hosts, table):
    """Rule 6: the longest `dealloc` of the final frees, median over hosts."""
    failed = []
    for cell in CELLS:
        if not hosts:
            break
        for arm in ARMS:
            value = statistics.median(median(h, cell, arm, "drain_max_us") for h in hosts)
            ok = value <= DRAIN_LIMIT_US if arm == "head" else ""
            if arm == "head" and not ok:
                failed.append(cell)
            table.add(6, cell, "all", "longest drain dealloc us %s" % arm,
                      (value, None, None, len(hosts)), DRAIN_LIMIT_US if arm == "head" else "", ok)
    return failed


def multithread(hosts, table):
    """Rules 1, 2 and 4 of the probe; returns (rule1, rule2 ok, memory fails)."""
    classes = sorted({h["cls"] for h in hosts})
    judged = [c for c in classes if sum(h["cls"] == c for h in hosts) >= MIN_HOSTS]
    covered = any("7763" in c for c in judged) and any(re.search(r"EPYC 9V", c) for c in judged)
    rule1_bad = []
    for cls in ["all"] + classes:
        mine = [h for h in hosts if cls in ("all", h["cls"])]
        if not mine:
            continue
        for num, den in (("head", "mi"), ("head", "base"), ("base", "mi")):
            ci = interval([geomean([ratio(h, c, "wall_us", num, den) for c in STREAMS]) for h in mine])
            judge = (num, den) == ("head", "mi") and (cls == "all" or cls in judged)
            ok = ci[2] is not None and ci[2] <= 1.10 if judge else ""
            if judge and not ok:
                rule1_bad.append(cls)
            table.add(1, "four256 (5 streams)", cls, "wall %s/%s" % (num, den), ci,
                      1.10 if judge else "", ok)
    batches = len({h["run"] for h in hosts})
    if not covered:
        rule1 = "NEEDS SECOND BATCH" if batches < 2 else "UNDECIDED"
    else:
        rule1 = "FAIL" if rule1_bad else "PASS"
    rule2 = bool(hosts)
    for cell in ONE:
        if not hosts:
            break
        ci = interval([ratio(h, cell, "wall_us") for h in hosts])
        ok = ci[2] is not None and ci[2] <= 1.02
        rule2 &= ok
        table.add(2, cell, "all", "wall head/base", ci, 1.02, ok)
    memory = []
    for cell in CELLS:
        if not hosts:
            break
        ci = interval([ratio(h, cell, "peak_mib") for h in hosts])
        ok = ci[0] <= 1.02
        if not ok:
            memory.append(cell)
        table.add(4, cell, "all", "peak RSS head/base", ci, 1.02, ok)
        table.add("price", cell, "all", "peak commit head/base",
                  interval([ratio(h, cell, "peak_commit_mib") for h in hosts]))
    if hosts:
        table.add("info", "four256warm", "all", "churn head/base",
                  interval([ratio(h, "four256warm", "churn_us") for h in hosts]))
    return rule1, rule2, memory


def regions_of(job, scenario, build):
    for row in job["diag"]:
        if row["build"] == build and row["scenario"] == scenario:
            force = ((row.get("record") or {}).get("large_region") or {}).get("in_force")
            return None if force is None else force["runs_carved"]
    return None


def pair_rules(pkg, table):
    """Rules 3 and 4 of the P651 run; returns (failed cells, open cells, memory
    fails, region evidence)."""
    jobs = pkg["jobs"]
    if not jobs:
        return [], ["no valid P651 job"], [], []
    failed, open_, memory, evidence = [], [], [], []
    for s in pkg["spec"]["scenarios"]:
        for cls in ["all"] + sorted({j["cls"] for j in jobs}):
            mine = [j for j in jobs if cls in ("all", j["cls"])]
            values = [j["direct"][s]["ratio"]["head/base"][0] for j in mine if j["direct"][s]["anchor_ok"]]
            if not values:
                if cls == "all":
                    open_.append(s)
                continue
            ci = interval(values)
            ok = ""
            if cls == "all":
                if len(values) < MIN_HOSTS:
                    open_.append(s)
                else:
                    ok = ci[0] <= 1.010 and ci[2] <= 1.03
                    if not ok:
                        failed.append(s)
            table.add(3, s, cls, "time head/base", ci, "1.010 / 1.03" if cls == "all" else "", ok)
        for metric, key, limit in (("peak RSS head/base", "peak_rss", 1.02),
                                   ("peak commit head/base", "peak_commit", None)):
            values = [j["direct"][s]["median"][key]["head"] / j["direct"][s]["median"][key]["base"]
                      for j in jobs if key in j["direct"][s]["median"]]
            if not values:
                if limit:
                    open_.append(s + " (no memory)")
                continue
            ci = interval(values)
            ok = ci[0] <= limit if limit else ""
            if limit and not ok:
                memory.append(s)
            table.add(4 if limit else "price", s, "all", metric, ci, limit or "", ok)
        carved = [regions_of(j, s, "B") for j in jobs]
        evidence.append((s, [regions_of(j, s, "A") for j in jobs], carved))
    return failed, open_, memory, evidence


def verdict(rule1, rule2, failed, open_, evidence, blocked):
    if rule1 is None:
        return "INCOMPLETE: no multi-thread log"
    if rule1 in ("NEEDS SECOND BATCH", "UNDECIDED"):
        return rule1
    if rule1 == "FAIL":
        return "RULE 1 FAILS: compare head/base; no landing without a clear gain"
    if blocked:
        return "DOES NOT LAND, card 174 NO-GO: rule 6 fails again in " + ", ".join(blocked)
    if open_:
        return "INCOMPLETE: " + ", ".join(sorted(set(open_)))
    used = [carved for s, _, carved in evidence if s == REGIONS]
    if not used or not used[0] or not all(used[0]):
        return "COORDINATOR DECIDES: %s did not use regions on every host" % REGIONS
    if not rule2:
        return "DOES NOT LAND: rule 2 fails"
    if not failed:
        return "LAND in production-fast"
    if len(failed) == 1:
        return "COORDINATOR DECIDES: rule 3, 4 or 6 fails in " + failed[0]
    return "DOES NOT LAND: rule 3, 4 or 6 fails in " + ", ".join(failed)


def derive(logs, pair, drain_blocks):
    hosts, voids = read_logs(logs)
    table = Table()
    rule1, rule2, memory = multithread(hosts, table)
    if not hosts:
        rule1 = None
    slow_free = drain_longest(hosts, table)
    phase_split(hosts, table)
    os_calls(hosts, table)
    pkg = R.load_package(B, pair)
    failed, open_, pair_memory, evidence = pair_rules(pkg, table)
    failed = sorted(set(failed + pair_memory + memory + slow_free))
    word = verdict(rule1, rule2, failed, open_, evidence, slow_free if drain_blocks else [])
    header = ["rule", "cell", "class", "metric", "hosts", "point", "low95", "high95", "limit", "result"]
    csv = "".join(",".join('"%s"' % v if "," in v else v for v in row) + "\n"
                  for row in [header] + table.rows)
    md = ["# %s digest (GENERATED by p692/p692_derive.py)" % SERIES, "", "## Verdict: " + word, "",
          "- probe hosts: %d, batches: %d; P651 jobs: %d" % (
              len(hosts), len({h["run"] for h in hosts}), len(pkg["jobs"]))]
    md += ["- void probe log: " + v for v in voids]
    md += ["- void P651: " + v for v in pkg["voids"]]
    md += ["", "Ratios: geometric mean over hosts, 95 % t interval over hosts.", "",
           "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(row) + " |" for row in table.rows]
    md += ["", "## Runs carved from regions, P651 diagnostic builds, per job", "",
           "| scenario | base | head |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % (s, " ".join(map(str, a)), " ".join(map(str, b))) for s, a, b in evidence]
    return csv, "\n".join(md) + "\n"


def main():
    ap = argparse.ArgumentParser()
    for name in ("--logs", "--pair", "--csv", "--md"):
        ap.add_argument(name, required=True, type=pathlib.Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--series", default="P692", choices=("P692", "P693"))
    ap.add_argument("--drain-blocks", action="store_true", help="a rule 6 failure forbids landing")
    a = ap.parse_args()
    global SERIES
    SERIES = a.series
    outputs = list(zip((a.csv, a.md), derive(a.logs, a.pair, a.drain_blocks)))
    if a.check:
        ok = all(p.is_file() and p.read_bytes() == t.encode("utf-8") for p, t in outputs)
        print("%s --check: %s" % (SERIES.lower(), "PASS" if ok else "FAIL"))
        return 0 if ok else 1
    for path, text in outputs:
        path.write_text(text, encoding="utf-8", newline="\n")
    print(outputs[1][1].split("\n")[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
