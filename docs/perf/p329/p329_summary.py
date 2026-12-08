#!/usr/bin/env python3
"""P329 cross-run summary: paired ratios, phase medians and G1 ratios derived from the committed raw records.

Cargo-free. Reads `<dir>/<set>/<runN>/data/raw.jsonl.gz` (probe sets `lever`, `medium`; judge set `g1`) and
`machine.txt` of each run. The probe ratios are recomputed here and cross-checked against the per-run reports of
`docs/perf/p313/p313_reducer.py` (3-decimal agreement, asserted).

usage: python3 p329_summary.py --dir <docs/perf/p329> [--write | --check]
  --write  regenerate p329_summary.md and p329_summary.csv in <dir>
  --check  fail unless the committed files equal the regenerated output
"""
import argparse
import gzip
import json
import math
import os
import re
import statistics
import sys

T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]
PROBE_CELLS = ["z1m-warm", "z1m-fresh", "realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm",
               "realloc-x1p25-1mib-copied", "realloc-x1p25-1mib-copied-warm"]
PHASE_CELLS = ["z1m-warm", "z1m-fresh", "realloc-x2-4mib-copied", "realloc-x2-4mib-copied-warm"]
SETS = {"lever": ("p329_report.md", 8), "medium": ("p329m_report.md", 4)}
G1_SCENARIOS = ["grow64", "grow1k", "growmix", "regrow", "wild", "phase", "large"]


def gm_ci(xs):
    ls = [math.log(x) for x in xs]
    n = len(ls)
    assert 2 <= n <= 31, n
    m = sum(ls) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in ls) / (n - 1))
    h = T975[n - 2] * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt(t):
    return "%.3f [%.3f; %.3f]" % t


def load_jsonl(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.startswith("{")]


def cpu_of(run_dir):
    for line in open(os.path.join(run_dir, "data", "machine.txt"), encoding="utf-8"):
        if line.startswith("cpu:"):
            m = re.search(r"EPYC (\w+)|Xeon\(R\) (\S+)", line)
            assert m, line
            return "EPYC " + m.group(1) if m.group(1) else "Xeon " + m.group(2)
    raise AssertionError("no cpu line in " + run_dir)


def probe_run(run_dir, report_name):
    recs = load_jsonl(os.path.join(run_dir, "data", "raw.jsonl.gz"))
    by = {}
    for r in recs:
        assert r["exit"] == 0, (run_dir, r["cell"] if "cell" in r else r.get("argv"))
        d = r["data"]
        by.setdefault((d["cell"], r["rep"], d["arm"]), []).append(d)
    reps = sorted({k[1] for k in by})
    assert len(reps) == 9, (run_dir, reps)
    ratios = {}
    for cell in PROBE_CELLS:
        for num, den in (("sefer-thp", "sefer"), ("sefer-thp", "mi"), ("sefer", "mi")):
            xs = []
            for rep in reps:
                a, b = by[(cell, rep, num)], by[(cell, rep, den)]
                assert len(a) == 6 and len(b) == 6, (run_dir, cell, rep, len(a), len(b))
                xs.append((sum(d["ns_per_op"] for d in a) / 6) / (sum(d["ns_per_op"] for d in b) / 6))
            ratios[(cell, num, den)] = gm_ci(xs)
    report = open(os.path.join(run_dir, report_name), encoding="utf-8").read()
    for line in report.splitlines():
        m = re.match(r"^\| (\S+) \| \d+ \| [^|]* \| [\d.]+ \| [\d.]+ \| [\d.]+ \| ([\d.]+) \[", line)
        if m and m.group(1) in PROBE_CELLS:
            # the report columns are sefer-thp/mi and sefer-thp/sefer
            cells = [c.strip() for c in line.split("|")[1:-1]]
            for col, key in ((6, "mi"), (7, "sefer")):
                rep_gm = float(cells[col].split()[0])
                mine = ratios[(m.group(1), "sefer-thp", key)][0]
                assert abs(rep_gm - mine) < 0.0006, (run_dir, m.group(1), key, rep_gm, mine)
    phase = {}
    adv = {}
    for cell in PROBE_CELLS:
        for arm in ("sefer", "sefer-thp", "mi"):
            ds = [d for (c, _r, a), v in by.items() if c == cell and a == arm for d in v]
            assert len(ds) == 54, (run_dir, cell, arm, len(ds))
            t = [d["phases"]["timed"] for d in ds]
            s = [d["phases"]["setup"] for d in ds]
            phase[(cell, arm)] = (
                statistics.median(x["minflt"] for x in t),
                statistics.median(x["rss_kb_delta"] for x in t),
                statistics.median(x["anon_huge_kb_end"] for x in t),
                statistics.median(a["rss_kb_delta"] + b["rss_kb_delta"] for a, b in zip(s, t)),
            )
            if arm == "sefer-thp":
                adv[cell] = sorted({d["thp_config"]["advised_bytes_delta"] for d in ds})
                for d in ds:
                    c = d["thp_config"]
                    assert c["requested"] == c["resolved"] == c["process"], (run_dir, cell)
                    assert c["config_conflicts_delta"] == 0 and c["tuple_conflicts_delta"] == 0
    return {"cpu": cpu_of(run_dir), "ratios": ratios, "phase": phase, "adv": adv}


def g1_run(run_dir):
    recs = [r for r in load_jsonl(os.path.join(run_dir, "data", "raw.jsonl.gz"))]
    by = {(r["rep"], r["scenario"], r["label"]): r for r in recs}
    reps = sorted({k[0] for k in by})
    assert len(reps) == 12, (run_dir, reps)
    out = {}
    for sc in G1_SCENARIOS:
        cols = {k: [] for k in ("m/b", "m/mi", "b/mi", "ctl/b", "rss m/b")}
        flt = {"m": [], "b": []}
        for rep in reps:
            b, m, c, mi = (by[(rep, sc, l)] for l in ("b", "m", "ctl", "mi"))
            cols["m/b"].append(m["ns_per_op"] / b["ns_per_op"])
            cols["m/mi"].append(m["ns_per_op"] / mi["ns_per_op"])
            cols["b/mi"].append(b["ns_per_op"] / mi["ns_per_op"])
            cols["ctl/b"].append(c["ns_per_op"] / b["ns_per_op"])
            cols["rss m/b"].append(m["peak_rss"] / b["peak_rss"])
            flt["m"].append(m["faults"])
            flt["b"].append(b["faults"])
        out[sc] = ({k: gm_ci(v) for k, v in cols.items()},
                   (round(sum(flt["m"]) / 12), round(sum(flt["b"]) / 12)))
    return {"cpu": cpu_of(run_dir), "g1": out}


def build(base):
    md = []
    csv = ["set,run,cpu,table,row,col,value"]

    def row(set_, run, cpu, table, r, c, v):
        csv.append('%s,%s,"%s",%s,"%s","%s","%s"' % (set_, run, cpu, table, r, c, v))

    md.append("<!-- generated by p329_summary.py; do not edit by hand -->")
    for set_, (report, n) in SETS.items():
        runs = ["run%d" % i for i in range(1, n + 1)]
        data = [probe_run(os.path.join(base, set_, r), report) for r in runs]
        md.append("")
        md.append("## Probe set `%s` (%d runs)" % (set_, n))
        arms_note = ("sefer-thp = whole usable span advised (patch of the measurement branch), sefer = default"
                     if set_ == "lever" else
                     "build with `medium-classes-wide`; sefer = default configuration of that build, sefer-thp = Always + 1 MiB minimum")
        md.append("")
        md.append("Arms: " + arms_note + ". Ratios are geometric means of nine paired repetitions [95% t interval].")
        for num, den, title in (("sefer", "mi", "Time ratio sefer / mimalloc"),
                                ("sefer-thp", "sefer", "Time ratio sefer-thp / sefer"),
                                ("sefer-thp", "mi", "Time ratio sefer-thp / mimalloc")):
            md.extend(["", title + ":", "", "| run | host | " + " | ".join(PROBE_CELLS) + " |",
                       "|---|---|" + "---:|" * len(PROBE_CELLS)])
            for r, d in zip(runs, data):
                vals = []
                for c in PROBE_CELLS:
                    v = fmt(d["ratios"][(c, num, den)])
                    vals.append(v)
                    row(set_, r, d["cpu"], "ratio_%s_over_%s" % (num, den), c, "gm_ci", v)
                md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))
        for qi, qname in ((0, "timed minor faults"), (1, "timed RSS delta KiB"), (2, "AnonHugePages at end of timed phase KiB"),
                          (3, "RSS delta KiB, setup + timed")):
            md.extend(["", "Median %s, sefer / sefer-thp / mimalloc:" % qname, "",
                       "| run | host | " + " | ".join(PHASE_CELLS) + " |", "|---|---|" + "---:|" * len(PHASE_CELLS)])
            for r, d in zip(runs, data):
                vals = []
                for c in PHASE_CELLS:
                    cell = " / ".join("%d" % d["phase"][(c, a)][qi] for a in ("sefer", "sefer-thp", "mi"))
                    vals.append(cell)
                    row(set_, r, d["cpu"], "phase_q%d" % qi, c, "sefer/sefer-thp/mi", cell)
                md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))
        md.extend(["", "Mechanism evidence, sefer-thp launches: distinct `advised_bytes_delta` (bytes), requested = resolved = process tuple and zero conflict deltas asserted on every launch:",
                   "", "| run | host | " + " | ".join(PROBE_CELLS) + " |", "|---|---|" + "---:|" * len(PROBE_CELLS)])
        for r, d in zip(runs, data):
            vals = [",".join(str(x) for x in d["adv"][c]) for c in PROBE_CELLS]
            for c, v in zip(PROBE_CELLS, vals):
                row(set_, r, d["cpu"], "advised_bytes", c, "distinct", v)
            md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))
    g1runs = ["run%d" % i for i in range(1, 4)]
    g1 = [g1_run(os.path.join(base, "g1", r)) for r in g1runs]
    md.extend(["", "## G1 judge set `g1` (3 runs, 12 repetitions, 7 scenarios)", "",
               "Labels: b = production build, m = production + `medium-classes-wide`, ctl = the base binary again (noise floor), mi = mimalloc. "
               "Ratios are geometric means of per-repetition ratios [95% t interval]; below 1 the numerator is faster or smaller."])
    for key, title in (("m/b", "Time ratio m / b"), ("m/mi", "Time ratio m / mi"), ("b/mi", "Time ratio b / mi"),
                       ("ctl/b", "Time ratio ctl / b (noise floor)"), ("rss m/b", "Peak RSS ratio m / b")):
        md.extend(["", title + ":", "", "| run | host | " + " | ".join(G1_SCENARIOS) + " |", "|---|---|" + "---:|" * len(G1_SCENARIOS)])
        for r, d in zip(g1runs, g1):
            vals = []
            for sc in G1_SCENARIOS:
                v = fmt(d["g1"][sc][0][key])
                vals.append(v)
                row("g1", r, d["cpu"], "g1_" + key.replace(" ", "_").replace("/", "_over_"), sc, "gm_ci", v)
            md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))
    md.extend(["", "Mean minor faults per run of the scenario, m / b:", "", "| run | host | " + " | ".join(G1_SCENARIOS) + " |",
               "|---|---|" + "---:|" * len(G1_SCENARIOS)])
    for r, d in zip(g1runs, g1):
        vals = []
        for sc in G1_SCENARIOS:
            v = "%d / %d" % d["g1"][sc][1]
            vals.append(v)
            row("g1", r, d["cpu"], "g1_faults", sc, "m/b", v)
        md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))
    return "\n".join(md) + "\n", "\n".join(csv) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args()
    md, csv = build(a.dir)
    pm, pc = os.path.join(a.dir, "p329_summary.md"), os.path.join(a.dir, "p329_summary.csv")
    if a.write:
        with open(pm, "w", encoding="utf-8", newline="\n") as f:
            f.write(md)
        with open(pc, "w", encoding="utf-8", newline="\n") as f:
            f.write(csv)
        print("wrote", pm, pc)
        return 0
    ok = open(pm, encoding="utf-8", newline="").read() == md and open(pc, encoding="utf-8", newline="").read() == csv
    print("check:", "identical" if ok else "DIFFERENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
