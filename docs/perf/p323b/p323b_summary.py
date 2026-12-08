#!/usr/bin/env python3
"""P323B cross-run summary: the corrected-repeat MT judge measurement (six CI-copy runs,
four CPU models) against the old P323 report.

Cargo-free, git-free, dependency-free (standard library only). Reads only:
  - docs/perf/p323b/run{1..6}/summary.csv   (committed reducer output, 52 cells each)
  - docs/perf/p323b/run{1..6}/data/machine.txt (host identification)
  - docs/perf/p323/p323_summary_all.csv     (old P323 per-cell points, derived by
    p323_summary.mjs from the committed per-run reducer summary.csv)

RATIO DEFINITION (stated explicitly): every "point" is Sefer/mimalloc normalized
time — the NUMERATOR is Sefer's per-unit time (xmalloc: ns per completed payload;
cache cases: ns per written byte via write_ops) and the DENOMINATOR is mimalloc's
same per-unit time, so a point BELOW 1.0 means Sefer took less time per unit than
mimalloc (Sefer faster) and a point ABOVE 1.0 means Sefer was slower. The point is
exp(mean over seeds of the per-seed mean log of the six permutation-paired rep
ratios); the 95% interval is a seed-cluster bootstrap (10,000 resamples,
random.Random(321)). LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1.

usage: python3 p323b_summary.py [--write | --check]
  --write  (re)generate p323b_summary.md and p323b_summary.csv next to this script
  --check  fail unless the committed files equal the regenerated output

Fixed verdict facts asserted (the script FAILS if any is false):
  - each run summary has exactly 52 cells with the same cell set as the old report
  - LOSS count is 0 in every run (312 ensembles over the six runs)
  - no point in any run reaches or exceeds 1.03
  - the per-run host assignment matches the committed machine.txt cpu lines
  - EXACT pinned observations (measured from the committed inputs, never
    assumed): overall lowest point 0.4237 at run4/xmalloc:remote:fixed64:4;
    overall highest point 1.0130 at run5/xmalloc:queue:mixed:2; the 36
    allocation-free queue controls span 0.9920 (run1/xmalloc:queue:mixed:1)
    to 1.0130 (run5/xmalloc:queue:mixed:2); per-run median points, matched-pair
    mean diffs over all 52 cells and over the 16 T=1 cells equal the generated
    tables; losses.jsonl holds exactly 13 per-seed flag lines and no ensemble
    LOSS decision
"""
import argparse
import csv
import io
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OLD_CSV = os.path.join(HERE, os.pardir, "p323", "p323_summary_all.csv")
RUNS = ("run1", "run2", "run3", "run4", "run5", "run6")
# Fixed host expectation per run (validated against machine.txt, never assumed).
EXPECT_HOST = {
    "run1": "AMD EPYC 7763 64-Core Processor".lower(),
    "run2": "AMD EPYC 7763 64-Core Processor".lower(),
    "run3": "AMD EPYC 9V45 96-Core Processor".lower(),
    "run4": "Intel(R) Xeon(R) Platinum 8573C".lower(),
    "run5": "AMD EPYC 7763 64-Core Processor".lower(),
    "run6": "AMD EPYC 9V74 80-Core Processor".lower(),
}
# Old P323 runs matched by exact CPU model.
OLD_RUN_OF_HOST = {
    "AMD EPYC 7763 64-Core Processor": "run1",
    "AMD EPYC 9V45 96-Core Processor": "run3",
}
# New CPU models with no old counterpart: new-point tables only.
NEW_ONLY = ("run4", "run6")
# The repeat covers exactly four distinct CPU models (7763 x3, 9V45, 8573C, 9V74).
assert len(set(EXPECT_HOST.values())) == 4


def host_of(run):
    for line in open(os.path.join(HERE, run, "data", "machine.txt"),
                     encoding="utf-8"):
        if line.startswith("cpu:"):
            # strip the "(N logical cores)" suffix; match the old report's host spelling
            return re.sub(r"\s*\(\d+ logical cores\)\s*$", "",
                          line[len("cpu:"):].strip())
    raise AssertionError("no cpu line in %s" % run)


def cells_of(run):
    path = os.path.join(HERE, run, "summary.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert len(rows) == 52, (run, len(rows))
    out = {}
    for r in rows:
        pt = float(r["point_sefer_mi"])
        out[r["cell"]] = {
            "case": r["case"], "point": pt,
            "lo": float(r["boot_ci_lo"]), "hi": float(r["boot_ci_hi"]),
            "decision": r["decision"], "loss": r["decision"] == "LOSS",
            "t": t_of(r["cell"]),
        }
    return out


def t_of(cell):
    f = cell.split(":")
    return int(f[-2] if cell.startswith("cache") else f[-1])


def load_old():
    rows = list(csv.DictReader(open(OLD_CSV, encoding="utf-8")))
    old = {}
    for r in rows:
        old[(r["run"], r["cell"])] = {
            "host": r["host"], "point": float(r["point"]),
            "lo": float(r["ci_lo"]), "hi": float(r["ci_hi"]),
        }
    return old


HOST_DISPLAY = {
    "INTEL(R) XEON(R) PLATINUM 8573C": "Intel(R) Xeon(R) Platinum 8573C",
    "AMD EPYC 7763 64-Core Processor": "AMD EPYC 7763 64-Core Processor",
    "AMD EPYC 9V45 96-Core Processor": "AMD EPYC 9V45 96-Core Processor",
    "AMD EPYC 9V74 80-Core Processor": "AMD EPYC 9V74 80-Core Processor",
}


def host_display(run):
    h = host_of(run)
    assert h in HOST_DISPLAY, h
    return HOST_DISPLAY[h]


def f4(v):
    return "%.4f" % v


def sgn(v):
    return "%+.4f" % v


def matched_diffs(runs, old, run, keys=None):
    orun = OLD_RUN_OF_HOST[host_of(run)]
    cells = sorted(keys) if keys is not None else sorted(runs[run])
    return [(runs[run][c]["point"] - old[(orun, c)]["point"], c) for c in cells]


def assert_facts(runs, old):
    for run, cells in runs.items():
        assert len(cells) == 52, run
        assert all(c["decision"] == "candidate" for c in cells.values()), run
        assert not any(c["loss"] for c in cells.values()), run
        assert all(c["point"] < 1.03 for c in cells.values()), run
        assert host_of(run).lower() == EXPECT_HOST[run], (run, host_of(run))
    assert len(runs) == 6
    all_cells = set(runs["run1"])
    for run, cells in runs.items():
        assert set(cells) == all_cells, run
    old_cells = set(c for (r, c) in old)
    assert old_cells == all_cells, "old cell set differs"
    for host, orun in OLD_RUN_OF_HOST.items():
        for cell in all_cells:
            assert old[(orun, cell)]["host"] == host, (orun, cell)
    # old run2 is the Intel host that has no repeat counterpart
    assert old[("run2", sorted(all_cells)[0])]["host"] == \
        "Intel(R) Xeon(R) 6975P-C"
    # exact overall extrema and queue-control range (pinned observations)
    all_pts = [(runs[r][c]["point"], r, c) for r in RUNS for c in runs[r]]
    omin, omax = min(all_pts), max(all_pts)
    assert (f4(omin[0]), omin[1], omin[2]) == OVERALL_MIN, omin
    assert (f4(omax[0]), omax[1], omax[2]) == OVERALL_MAX, omax
    q = [(p, r, c) for (p, r, c) in all_pts if ":queue:" in c]
    assert len(q) == QUEUE_N, len(q)
    qmin, qmax = min(q), max(q)
    assert (f4(qmin[0]), qmin[1], qmin[2]) == QUEUE_MIN, qmin
    assert (f4(qmax[0]), qmax[1], qmax[2]) == QUEUE_MAX, qmax
    # per-run medians and matched-pair means (pinned)
    for run in RUNS:
        assert f4(median_of(runs[run])) == MEDIAN[run], run
    for run in MATCHED_RUNS:
        d52 = matched_diffs(runs, old, run)
        assert len(d52) == 52, run
        assert f4(sum(d for d, _ in d52) / len(d52)) == MEAN52[run], run
        t1 = [c for c in runs[run] if runs[run][c]["t"] == 1]
        assert len(t1) == 16, (run, len(t1))
        d1 = matched_diffs(runs, old, run, t1)
        assert f4(sum(d for d, _ in d1) / len(d1)) == MEANT1[run], run
    # per-seed flag lines: exactly FLAG_LINES, no ensemble LOSS among them
    assert loss_flags() == FLAG_LINES, loss_flags()


def extrema(cells):
    hi = max(cells, key=lambda c: cells[c]["point"])
    lo = min(cells, key=lambda c: cells[c]["point"])
    return lo, hi


def median_of(cells):
    return statistics.median(c["point"] for c in cells.values())


def loss_flags():
    """Count per-seed CI-lower-bound flag lines in losses.jsonl.

    Every line must be a per-seed flag (`decision` != LOSS); an ensemble-level
    LOSS line anywhere would contradict the 0-LOSS verdict and fail the run.
    """
    n = 0
    for run in RUNS:
        path = os.path.join(HERE, run, "losses.jsonl")
        for line in open(path, encoding="utf-8"):
            if line.strip():
                d = json.loads(line)
                assert d["decision"] != "LOSS", (run, d)
                n += 1
    return n


# Exact observed values pinned by assert_facts below (measured, never assumed).
OVERALL_MIN = ("0.4237", "run4", "xmalloc:remote:fixed64:4")
OVERALL_MAX = ("1.0130", "run5", "xmalloc:queue:mixed:2")
QUEUE_MIN = ("0.9920", "run1", "xmalloc:queue:mixed:1")
QUEUE_MAX = ("1.0130", "run5", "xmalloc:queue:mixed:2")
QUEUE_N = 36
FLAG_LINES = 13
MATCHED_RUNS = ("run1", "run2", "run3", "run5")
# Pinned per-run median points (f4) and matched-pair mean diffs (f4).
MEDIAN = {"run1": "0.7257", "run2": "0.7398", "run3": "0.8365",
          "run4": "0.8049", "run5": "0.7305", "run6": "0.7660"}
MEAN52 = {"run1": "0.0191", "run2": "0.0161", "run3": "0.0336",
          "run5": "0.0185"}
MEANT1 = {"run1": "0.0189", "run2": "0.0073", "run3": "0.0194",
          "run5": "0.0149"}


def build_md(runs, old):
    md = [
        "# P323B summary — corrected-repeat MT judge across six runs, four CPU models",
        "",
        "Derived by `p323b_summary.py` (standard library only) from the committed",
        "per-run reducer `summary.csv` (52 cells per run) and `data/machine.txt`,",
        "compared against the old P323 summary `docs/perf/p323/p323_summary_all.csv`.",
        "",
        "Ratio definition: every point is **Sefer/mimalloc normalized time** — the",
        "numerator is Sefer's per-unit time (xmalloc: ns per completed payload; cache",
        "cases: ns per written byte via `write_ops`) and the denominator is mimalloc's",
        "same per-unit time, so **below 1.0 = Sefer faster**. Ensemble point =",
        "exp(mean over seeds of per-seed mean log of six permutation-paired rep ratios);",
        "95% interval = seed-cluster bootstrap (10,000 resamples, random.Random(321)).",
        "LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1; `candidate` =",
        "16 seeds and not a loss.",
        "",
        "Fixed facts asserted by the script: exactly 52 cells per run with the same",
        "cell set as the old report; **0 LOSS in 312 ensembles** over the six runs;",
        "**no point reaches or exceeds 1.03** in any run.",
        "",
        "## Per run: host, ensembles, LOSS, extrema",
        "",
        "| run | host | cells | LOSS | points >= 1.03 | points >= 1 | points >= 0.95 | median point | lowest point (cell) | highest point (cell) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for run in RUNS:
        cells = runs[run]
        lo, hi = extrema(cells)
        pts = [c["point"] for c in cells.values()]
        md.append(
            "| %s | %s | %d | %d | %d | %d | %d | %s | %s (%s) | %s (%s) |" % (
                run, host_display(run), len(cells),
                sum(1 for c in cells.values() if c["loss"]),
                sum(1 for p in pts if p >= 1.03),
                sum(1 for p in pts if p >= 1.0),
                sum(1 for p in pts if p >= 0.95),
                f4(median_of(cells)),
                f4(cells[lo]["point"]), lo,
                f4(cells[hi]["point"]), hi))
    md += [
        "",
        "Total: %d ensembles (6 runs x 52 cells), 0 LOSS, 0 points >= 1.03." %
        (6 * 52),
        "",
        "Overall extrema and queue-control range (asserted exact): the lowest",
        "point anywhere is %s (`%s`, %s) and the highest is %s (`%s`, %s);" % (
            OVERALL_MIN[0], OVERALL_MIN[2], OVERALL_MIN[1],
            OVERALL_MAX[0], OVERALL_MAX[2], OVERALL_MAX[1]),
        "the %d allocation-free `xmalloc:queue` controls (numerator Sefer" % QUEUE_N,
        "per-unit time, denominator mimalloc per-unit time) span %s (`%s`," % (
            QUEUE_MIN[0], QUEUE_MIN[2]),
        "%s) to %s (`%s`, %s)." % (
            QUEUE_MIN[1], QUEUE_MAX[0], QUEUE_MAX[2], QUEUE_MAX[1]),
        "",
        "Per-seed flags: %d `losses.jsonl` lines across the six runs, all" % FLAG_LINES,
        "per-seed CI-lower-bound flags (decision != LOSS; no ensemble is",
        "flagged) — asserted by the script.",
        "",
        "## Old-to-new comparisons, exact CPU-model matches",
        "",
        "Only runs on a CPU model that also appears in the old P323 data are",
        "compared: the three new AMD EPYC 7763 runs (run1, run2, run5) against the",
        "old 7763 run1, and the new AMD EPYC 9V45 run3 against the old 9V45 run3.",
        "Diff = new point − old point (negative = Sefer improved further relative",
        "to mimalloc). The 95% CI shown is the NEW run's bootstrap interval.",
        "The old Intel(R) Xeon(R) 6975P-C (old run2) has no repeat counterpart;",
        "the new Intel(R) Xeon(R) Platinum 8573C (run4) and AMD EPYC 9V74 (run6)",
        "have no old counterpart and get new-point tables only.",
        "",
    ]
    for run in RUNS:
        if run in NEW_ONLY:
            continue
        host = host_of(run)
        orun = OLD_RUN_OF_HOST[host]
        md += ["### %s: new %s vs old %s" % (host, run, orun), "",
               "| cell | case | T | old point | new point | diff | new 95% CI |",
               "|---|---|---:|---:|---:|---:|---|"]
        for cell in sorted(runs[run]):
            o = old[(orun, cell)]
            n = runs[run][cell]
            md.append("| %s | %s | %d | %s | %s | %s | [%s; %s] |" % (
                cell, n["case"], n["t"], f4(o["point"]), f4(n["point"]),
                sgn(n["point"] - o["point"]), f4(n["lo"]), f4(n["hi"])))
        md.append("")
    md += [
        "### T=1 cells only (single-threaded), old vs new on matched hosts",
        "",
        "| cell | case | old run | old point | new run | new point | diff | new 95% CI |",
        "|---|---|---|---:|---|---:|---:|---|",
    ]
    for run in RUNS:
        if run in NEW_ONLY:
            continue
        host = host_of(run)
        orun = OLD_RUN_OF_HOST[host]
        t1 = sorted(c for c in runs[run] if runs[run][c]["t"] == 1)
        assert len(t1) == 16, (run, len(t1))
        for cell in t1:
            o = old[(orun, cell)]
            n = runs[run][cell]
            md.append("| %s | %s | %s | %s | %s | %s | %s | [%s; %s] |" % (
                cell, n["case"], orun, f4(o["point"]), run, f4(n["point"]),
                sgn(n["point"] - o["point"]), f4(n["lo"]), f4(n["hi"])))
    md += [
        "",
        "### Matched-pair mean diffs (new point minus old point; numerator"
        " Sefer per-unit time, denominator mimalloc per-unit time, both sides)",
        "",
        "| new run | old run | mean diff, all 52 cells | mean diff, 16 T=1 cells | largest T=1 diff (cell) |",
        "|---|---|---:|---:|---|",
    ]
    for run in RUNS:
        if run in NEW_ONLY:
            continue
        orun = OLD_RUN_OF_HOST[host_of(run)]
        d52 = matched_diffs(runs, old, run)
        t1 = [c for c in runs[run] if runs[run][c]["t"] == 1]
        d1 = matched_diffs(runs, old, run, t1)
        big = max(d1)
        md.append("| %s | %s | %s | %s | %s (`%s`) |" % (
            run, orun,
            sgn(sum(d for d, _ in d52) / len(d52)),
            sgn(sum(d for d, _ in d1) / len(d1)),
            sgn(big[0]), big[1]))
    md += [
        "",
        "## Saved cells: point >= 0.95 (weakest Sefer advantages, closest to parity)",
        "",
        "| run | host | cells with point >= 0.95 |",
        "|---|---|---|",
    ]
    for run in RUNS:
        cells = runs[run]
        near = sorted((c for c in cells if cells[c]["point"] >= 0.95),
                      key=lambda c: -cells[c]["point"])
        md.append("| %s | %s | %s |" % (run, host_display(run), "; ".join(
            "`%s` %s" % (c, f4(cells[c]["point"])) for c in near) or "none"))
    md += [
        "",
        "## Largest old-to-new shifts (matched hosts, by |diff| over all 52 cells)",
        "",
        "| rank | new run | old run | cell | old point | new point | diff |",
        "|---:|---|---|---|---:|---:|---:|",
    ]
    shifts = []
    for run in RUNS:
        if run in NEW_ONLY:
            continue
        orun = OLD_RUN_OF_HOST[host_of(run)]
        for cell in runs[run]:
            o = old[(orun, cell)]
            n = runs[run][cell]
            shifts.append((abs(n["point"] - o["point"]), run, orun, cell,
                           o["point"], n["point"]))
    shifts.sort(reverse=True)
    top = shifts[:10]
    for i, (d, run, orun, cell, op, np_) in enumerate(top, 1):
        md.append("| %d | %s | %s | %s | %s | %s | %s |" % (
            i, run, orun, cell, f4(op), f4(np_), sgn(np_ - op)))
    md += [
        "",
        "## New CPU models without an old counterpart: new-point tables only",
        "",
    ]
    for run in NEW_ONLY:
        cells = runs[run]
        lo, hi = extrema(cells)
        md += ["### %s — %s (%s)" % (run, host_display(run),
               "lowest %s %s, highest %s %s" % (
                   f4(cells[lo]["point"]), lo,
                   f4(cells[hi]["point"]), hi)),
               "",
               "| cell | case | T | point | 95% CI |",
               "|---|---|---:|---:|---|"]
        for cell in sorted(cells):
            n = cells[cell]
            md.append("| %s | %s | %d | %s | [%s; %s] |" % (
                cell, n["case"], n["t"], f4(n["point"]),
                f4(n["lo"]), f4(n["hi"])))
        md.append("")
    md += [
        "Ensemble count / LOSS count / extrema (asserted): %d ensembles across" % (6 * 52),
        "six runs and four CPU models, 0 LOSS ensembles, no point >= 1.03 in",
        "any run, %d per-seed flag lines and no ensemble LOSS; overall lowest" % FLAG_LINES,
        "point %s (`%s`, %s), overall highest %s (`%s`, %s); queue controls" % (
            OVERALL_MIN[0], OVERALL_MIN[2], OVERALL_MIN[1],
            OVERALL_MAX[0], OVERALL_MAX[2], OVERALL_MAX[1]),
        "%d of %d, range %s (`%s`, %s) to %s (`%s`, %s); per-run lowest points" % (
            QUEUE_N, 6 * 52,
            QUEUE_MIN[0], QUEUE_MIN[2], QUEUE_MIN[1],
            QUEUE_MAX[0], QUEUE_MAX[2], QUEUE_MAX[1]),
        "range %s..%s and highest points range %s..%s (all on xmalloc:queue" % (
            f4(min(min(c["point"] for c in runs[r].values()) for r in RUNS)),
            f4(max(min(c["point"] for c in runs[r].values()) for r in RUNS)),
            f4(min(max(c["point"] for c in runs[r].values()) for r in RUNS)),
            f4(max(max(c["point"] for c in runs[r].values()) for r in RUNS))),
        "cells). Median point per run: %s." % ", ".join(
            "%s %s" % (r, MEDIAN[r]) for r in RUNS),
        "",
    ]
    return "\n".join(md) + "\n"


def build_csv(runs, old):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(("run", "host", "cell", "case", "t", "old_run", "old_point",
                "new_point", "diff", "new_ci_lo", "new_ci_hi", "matched"))
    for run in RUNS:
        host = host_of(run)
        matched = run not in NEW_ONLY
        orun = OLD_RUN_OF_HOST[host] if matched else ""
        for cell in sorted(runs[run]):
            n = runs[run][cell]
            op = old[(orun, cell)]["point"] if matched else ""
            w.writerow((run, host, cell, n["case"], n["t"], orun, op,
                        f4(n["point"]),
                        sgn(n["point"] - op) if matched else "",
                        f4(n["lo"]), f4(n["hi"]), "yes" if matched else "no"))
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = ap.parse_args()
    runs = {run: cells_of(run) for run in RUNS}
    old = load_old()
    assert_facts(runs, old)
    md = build_md(runs, old)
    body = build_csv(runs, old)
    md_path = os.path.join(HERE, "p323b_summary.md")
    csv_path = os.path.join(HERE, "p323b_summary.csv")
    if args.write:
        with open(md_path, "w", encoding="utf-8", newline="") as f:
            f.write(md)
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write(body)
        print("p323b_summary --write: wrote %s and %s" % (md_path, csv_path))
    else:
        for path, want in ((md_path, md), (csv_path, body)):
            with open(path, "r", encoding="utf-8", newline="") as f:
                if f.read() != want:
                    raise SystemExit("p323b_summary --check: %s differs" % path)
        print("p323b_summary --check: ok")


if __name__ == "__main__":
    main()
