#!/usr/bin/env python3
"""P337 summary: per-cell five-arm timing summary from a P337 slot run.

Cargo-free, dependency-free, independent of the P337 driver and reducer
(reads only their outputs). Reads `<dir>/data/raw.jsonl[.gz]` +
`<dir>/data/machine.txt` and computes, from the raw records only:

  - per cell, per arm: mean timed ns_per_op over all of that arm's launches
    (9 reps x 120 permutations = 1080 launches per arm per cell);
  - per cell, per Sefer arm: the ratio against `mi` and against `sefer`
    (mean-based, for orientation — the paired geometric-mean CIs live in the
    strict reducer's report);
  - per cell, per arm: median timed ns_per_op and the record count.

usage: python3 p337_summary.py --dir <run dir> [--write | --check]
  --write  regenerate p337_summary.md and p337_summary.csv in <dir>
  --check  fail unless the committed files equal the regenerated output
"""
import argparse
import gzip
import json
import os
import statistics
import sys

ARMS = ("mi", "sefer", "sefer-alloc-only", "sefer-realloc-move",
        "sefer-usable-prefix")
CELLS = ["z1m-warm", "z1m-fresh", "realloc-x2-4mib-copied",
         "realloc-x1p25-1mib-copied", "realloc-x2-4mib-copied-warm",
         "realloc-x1p25-1mib-copied-warm"]
SEFER_ARMS = tuple(a for a in ARMS if a != "mi")


def load(dir_path):
    data_dir = os.path.join(dir_path, "data")
    raw = os.path.join(data_dir, "raw.jsonl")
    path = raw + ".gz" if not os.path.isfile(raw) else raw
    opener = gzip.open if path.endswith(".gz") else open
    recs = []
    with opener(path, "rt", encoding="utf8") as f:
        for line in f:
            if line.startswith("{"):
                recs.append(json.loads(line))
    with open(os.path.join(data_dir, "machine.txt"), encoding="utf8") as f:
        machine = {}
        for line in f:
            if ":" in line:
                k, v = line.split(":", 1)
                machine[k.strip()] = v.strip()
    return recs, machine


def summarize(recs):
    vals = {}
    for r in recs:
        cell = r["cell"]
        assert cell in CELLS, cell
        d = r["data"]
        vals.setdefault((cell, r["arm"]), []).append(d["ns_per_op"])
    cells_seen = sorted({c for c, _ in vals})
    assert set(cells_seen) == set(CELLS), cells_seen
    means = {}
    for cell in CELLS:
        means[cell] = {}
        for arm in ARMS:
            xs = vals.get((cell, arm), [])
            assert len(xs) == 1080, f"{cell}/{arm}: {len(xs)} launches, want 1080"
            means[cell][arm] = {"mean": sum(xs) / len(xs),
                                "median": statistics.median(xs), "n": len(xs)}
    return means


def emit(means, machine):
    rows_csv = ["cell,arm,n,ns_per_op_mean,ns_per_op_median,ratio_vs_mi,ratio_vs_sefer"]
    md = [
        "# P337 summary — five-arm per-cell means", "",
        "Derived only from the raw JSONL + machine identity (mean-based;",
        "paired geometric-mean CIs and the strict schedule/oracle validation",
        "live in the reducer's report).", "",
        f"HEAD `{machine.get('git HEAD', '?')}`, {machine.get('rustc', '?')},",
        f"CPU: {machine.get('cpu', '?')}, THP: {machine.get('THP enabled', '?')}.",
        "", "| cell | arm | n | mean ns/op | median ns/op | vs mi | vs sefer |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for cell in CELLS:
        for arm in ARMS:
            m = means[cell][arm]
            vs_mi = m["mean"] / means[cell]["mi"]["mean"]
            vs_sefer = (m["mean"] / means[cell]["sefer"]["mean"]
                        if arm != "sefer" else 1.0)
            rows_csv.append(f"{cell},{arm},{m['n']},{m['mean']:.3f},"
                            f"{m['median']:.3f},{vs_mi:.4f},"
                            f"{'1.0000' if arm == 'sefer' else f'{vs_sefer:.4f}'}")
            md.append(f"| {cell} | {arm} | {m['n']} | {m['mean']:.3f} | "
                      f"{m['median']:.3f} | {vs_mi:.3f} | "
                      f"{'1.000' if arm == 'sefer' else f'{vs_sefer:.3f}'} |")
    return "\n".join(md) + "\n", "\n".join(rows_csv) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    recs, machine = load(args.dir)
    md, csv = emit(summarize(recs), machine)
    md_path = os.path.join(args.dir, "p337_summary.md")
    csv_path = os.path.join(args.dir, "p337_summary.csv")
    if args.write:
        with open(md_path, "w", encoding="utf8", newline="") as f:
            f.write(md)
        with open(csv_path, "w", encoding="utf8", newline="") as f:
            f.write(csv)
        print(f"p337_summary: wrote {md_path} and {csv_path}")
        return
    if args.check:
        with open(md_path, "r", encoding="utf8", newline="") as f:
            assert f.read() == md, f"p337_summary.md mismatch for {args.dir}"
        with open(csv_path, "r", encoding="utf8", newline="") as f:
            assert f.read() == csv, f"p337_summary.csv mismatch for {args.dir}"
        print(f"p337_summary --check: ok ({args.dir})")
        return
    sys.stdout.write(md)


if __name__ == "__main__":
    main()
