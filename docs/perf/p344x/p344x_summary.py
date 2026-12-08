#!/usr/bin/env python3
"""P344x cross-run summary: paired ratios of the uniform-advice build against
the base build and mimalloc, plus the full smaps VMA accounting.

Cargo-free, Python stdlib only. Reads `run1..3/` next to this script
(raw.jsonl, machine.txt, status.txt, bin.sha256, smaps/*.json) and the
committed prototype patches in `proto/`; the script is invoked from the repo
root as `python -I docs/perf/p344x/p344x_summary.py --write|--check` and
resolves its input/output directory from its own location (__file__), so no
external path or `--dir` argument is needed.

usage: python -I docs/perf/p344x/p344x_summary.py --write|--check
  --write  regenerate p344x_summary.md and p344x_summary.csv here
  --check  fail unless the committed files equal the regenerated output

Labels (paired rotation, seed 1, scale 1, 12 repetitions x 7 scenarios):
  b   = production build (vb),                 arm "sefer"
  x   = production + cfg p344_uniform_advice (vx), arm "sefer"
  ctl = the production binary again (vb),      arm "sefer"  (noise floor)
  mi  = mimalloc (vb with the mi allocator),   arm "mi"

smaps JSONs (separate captured runs, never mixed into the timed records) are
taken for the six scenarios grow64, growmix, regrow, wild, phase, large and
the arms b/x/mi only; there is no grow1k smaps snapshot and no ctl snapshot.

VMA size buckets and the hg/nh classification come from the judge side
(`proto/p344_judge_vma_map.patch`: bucket upper bounds 64 KiB, 256 KiB,
2 MiB, 4 MiB, 8 MiB over ALL VMAs; `vma_count`/`top_vmas` stay resident-only);
this script reports those aggregates verbatim and asserts complete
accounting — it does not re-derive or invent thresholds.

The key P344 claims checked against the data are the uniform-advice (x) vs
base (b) TOTAL VMA counts (vma_total_count) of grow64 660 -> 113, growmix
700 -> 81 and regrow 372 -> 65. The slot runs vary slightly run-to-run (e.g.
b-grow64 totals 659/662/661 and run1 growmix b is 699, one below the claimed
700), so the assertion accepts +/-2 around each claimed value for every run
and the exact observed counts per run are printed in the report; nothing is
assumed true without that check passing. Beyond the +/-2 claim tolerance,
evidence-backed DIRECTION invariants are asserted exactly (no tolerance):
for every growth scenario (grow64, growmix, regrow) and every run, the x arm
has strictly fewer total VMAs and strictly fewer 4-8 MiB bucket VMAs than b.

Two timing/RSS invariants are asserted against the data before anything is
reported: (a) the peak-RSS geometric-mean ratio x/b lies within 0.001 of 1.000
in each of the 21 run/scenario cells, and (b) the ONLY x/b 95% intervals that
exclude 1 are exactly run2 grow1k 0.986 [0.973; 0.999], run3 growmix
0.991 [0.982; <1] and run3 regrow 0.985 [0.978; 0.992]. The run3 growmix
upper bound is strictly below 1 in the data but DISPLAYS as "1.000" because
the report formats to three decimals; the assessment text says so explicitly.

Timing reading: all seven x/b point estimates round to 1.00 in every run and
the peak-RSS geometric-mean ratio x/b is 1.000 within 0.001 everywhere; the
x/b intervals that exclude 1 are the three asserted cells named above. The
overall evidence is insufficient for a speedup claim and shows no uniform
trend: NO-GO as an acceleration.
"""
RSS_TOL = 0.001
# the only run/scenario cells whose x/b 95% interval excludes 1 (asserted)
EXPECTED_SIG = {("run2", "grow1k"), ("run3", "growmix"), ("run3", "regrow")}
import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys

T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]
SCENARIOS = ["grow64", "grow1k", "growmix", "regrow", "wild", "phase", "large"]
SMAPS_SCENARIOS = ["grow64", "growmix", "regrow", "wild", "phase", "large"]
SMAPS_ARMS = ["b", "x", "mi"]
LABELS = ["b", "x", "ctl", "mi"]
LABEL_ARM = {"b": "sefer", "x": "sefer", "ctl": "sefer", "mi": "mi"}
RUNS = ["run1", "run2", "run3"]
BUCKETS = ["lt_64_kib", "64_to_256_kib", "256_kib_to_2_mib", "2_to_4_mib", "4_to_8_mib", "ge_8_mib"]
# ops per scenario at scale 1, asserted against every timed record (identity).
EXPECTED_OPS = {"grow64": 33554432, "grow1k": 2097152, "growmix": 2920386, "regrow": 2191530,
                "wild": 8573461, "phase": 36626747, "large": 10374}
# Claimed uniform-advice (x) vs base (b) total VMA counts; each observed count
# must lie within +/-2 of the claimed value in every run (see module docstring).
CLAIM_TOL = 2
VMA_CLAIMS = {"grow64": (660, 113), "growmix": (700, 81), "regrow": (372, 65)}
# growth scenarios where the x arm must have STRICTLY fewer total VMAs and
# fewer 4-8 MiB bucket VMAs than b in every run (no tolerance)
GROWTH_SCENARIOS = ["grow64", "growmix", "regrow"]
PATCHES = {"p344_uniform_advice": "p344_uniform_advice.patch",
           "p344_judge_vma_map": "p344_judge_vma_map.patch"}
RATIOS = ["x_over_b", "ctl_over_b", "b_over_mi", "x_over_mi", "peak_rss_x_over_b"]
RATIO_TITLES = {"x_over_b": "Time ratio x / b (uniform advice vs base)",
                "ctl_over_b": "Time ratio ctl / b (noise floor)",
                "b_over_mi": "Time ratio b / mi",
                "x_over_mi": "Time ratio x / mi",
                "peak_rss_x_over_b": "Peak RSS ratio x / b (numerator x, denominator b)"}


def gm_ci(xs):
    """Paired geometric mean of the ratios and the 95% Student-t interval
    over the natural-log ratios (n-1 = 11 degrees of freedom)."""
    ls = [math.log(x) for x in xs]
    n = len(ls)
    assert n == 12, n
    m = sum(ls) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in ls) / (n - 1))
    h = T975[n - 2] * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt(t):
    return "%.3f [%.3f; %.3f]" % t


def base_dir():
    return os.path.dirname(os.path.abspath(__file__))


def parse_bin_sha256(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^([0-9a-f]{64})  \S*/(vb|vx)$", line.rstrip("\n"))
        assert m, line
        out[m.group(2)] = m.group(1)
    assert set(out) == {"vb", "vx"}, out
    return out


def parse_thp(machine_txt):
    for line in open(machine_txt, encoding="utf-8"):
        if line.startswith("THP enabled:"):
            return line.rstrip("\n").split("THP enabled: ", 1)[1]
    raise AssertionError("no THP line in " + machine_txt)


def cpu_of(run_dir):
    for line in open(os.path.join(run_dir, "machine.txt"), encoding="utf-8"):
        if line.startswith("cpu:"):
            m = re.search(r"EPYC (\w+)|Xeon\(R\) (\S+)", line)
            assert m, line
            return "EPYC " + m.group(1) if m.group(1) else "Xeon " + m.group(2)
    raise AssertionError("no cpu line in " + run_dir)


def load_timed(run_dir):
    recs = [json.loads(l) for l in open(os.path.join(run_dir, "raw.jsonl"), encoding="utf-8")
            if l.startswith("{")]
    by = {}
    for r in recs:
        key = (r["rep"], r["scenario"], r["label"])
        assert key not in by, ("duplicate record", run_dir, key)
        # identity of every record
        assert r["arm"] == LABEL_ARM[r["label"]], (run_dir, key, r["arm"])
        assert r["seed"] == 1 and r["scale"] == 1, (run_dir, key)
        assert r["ops"] == EXPECTED_OPS[r["scenario"]], (run_dir, key, r["ops"])
        assert r["smaps_errors"] == 0, (run_dir, key, r["smaps_errors"])
        by[key] = r
    reps = sorted({k[0] for k in by})
    assert reps == list(range(1, 13)), (run_dir, reps)
    for sc in SCENARIOS:
        for rep in reps:
            for lb in LABELS:
                assert (rep, sc, lb) in by, (run_dir, sc, rep, lb)
            # checksum equality across ALL FOUR labels of the pair
            cs = {by[(rep, sc, lb)]["checksum"] for lb in LABELS}
            assert len(cs) == 1, (run_dir, sc, rep, cs)
    return by


def load_smaps(run_dir):
    out = {}
    for arm in SMAPS_ARMS:
        for sc in SMAPS_SCENARIOS:
            d = json.load(open(os.path.join(run_dir, "smaps", "%s-%s.json" % (arm, sc)), encoding="utf-8"))
            # complete accounting, exactly as produced by the judge patch
            fl = d["vma_flags"]
            assert fl["total"] == fl["hg"]["count"] + fl["nh"]["count"] + fl["neither"]["count"], (run_dir, arm, sc)
            assert fl["total"] == d["vma_total_count"], (run_dir, arm, sc)
            assert fl["hg"]["rss_kib"] + fl["nh"]["rss_kib"] + fl["neither"]["rss_kib"] == d["rss_total_kib"], (run_dir, arm, sc)
            assert fl["hg"]["anon_huge_kib"] + fl["nh"]["anon_huge_kib"] + fl["neither"]["anon_huge_kib"] == d["anon_huge_pages_total_kib"], (run_dir, arm, sc)
            bk = d["vma_size_buckets"]
            assert set(bk) == set(BUCKETS), (run_dir, arm, sc, sorted(bk))
            assert sum(bk[b]["count"] for b in BUCKETS) == d["vma_total_count"], (run_dir, arm, sc)
            assert sum(bk[b]["rss_kib"] for b in BUCKETS) == d["rss_total_kib"], (run_dir, arm, sc)
            assert sum(bk[b]["anon_huge_kib"] for b in BUCKETS) == d["anon_huge_pages_total_kib"], (run_dir, arm, sc)
            assert d["vma_count"] <= d["vma_total_count"], (run_dir, arm, sc)
            # every displayed field must be a well-formed nonnegative count
            for k in ("vma_total_count", "vma_count"):
                assert isinstance(d[k], int) and d[k] >= 0, (run_dir, arm, sc, k)
            for part in ("total", "hg", "nh", "neither"):
                c = fl[part] if part == "total" else fl[part]["count"]
                assert isinstance(c, int) and c >= 0, (run_dir, arm, sc, part, c)
            for b in BUCKETS:
                assert isinstance(bk[b]["count"], int) and bk[b]["count"] >= 0, (run_dir, arm, sc, b)
                assert bk[b]["rss_kib"] >= 0 and bk[b]["anon_huge_kib"] >= 0, (run_dir, arm, sc, b)
            out[(arm, sc)] = d
    return out


def check_vma_claims(run_smaps):
    """Assert the claimed uniform-advice vs base total VMA counts are present
    in the data (within +/-2 per run) and return the exact observed pairs."""
    observed = {}
    for sc, (cb, cx) in VMA_CLAIMS.items():
        pairs = []
        for run, sm in run_smaps.items():
            tb, tx = sm[("b", sc)]["vma_total_count"], sm[("x", sc)]["vma_total_count"]
            assert abs(tb - cb) <= CLAIM_TOL and abs(tx - cx) <= CLAIM_TOL, (run, sc, tb, tx, cb, cx)
            pairs.append((tb, tx))
        observed[sc] = pairs
    # direction invariants, exact (no tolerance): in every run the x arm must
    # have strictly fewer total VMAs and strictly fewer 4-8 MiB VMAs than b
    for sc in GROWTH_SCENARIOS:
        for run, sm in run_smaps.items():
            bb, xx = sm[("b", sc)], sm[("x", sc)]
            assert xx["vma_total_count"] < bb["vma_total_count"], (run, sc)
            assert xx["vma_size_buckets"]["4_to_8_mib"]["count"] < \
                bb["vma_size_buckets"]["4_to_8_mib"]["count"], (run, sc)
    return observed


def load_run(run_dir):
    machine_lines = open(os.path.join(run_dir, "machine.txt"), encoding="utf-8").read().splitlines()
    commit = [l.split("git HEAD: ", 1)[1].strip() for l in machine_lines if l.startswith("git HEAD: ")][0]
    # status.txt is `git status --short` captured at build time: empty means a
    # clean worktree. Its content (or emptiness) is reported as observed.
    status_txt = open(os.path.join(run_dir, "status.txt"), encoding="utf-8").read()
    # commit identity must be present and the captured worktree clean
    assert commit, run_dir
    assert status_txt == "", (run_dir, "status.txt not empty", status_txt)
    return {"cpu": cpu_of(run_dir),
            "thp": parse_thp(os.path.join(run_dir, "machine.txt")),
            "sha": parse_bin_sha256(os.path.join(run_dir, "bin.sha256")),
            "commit": commit,
            "status_txt": status_txt,
            "timed": load_timed(run_dir),
            "smaps": load_smaps(run_dir)}


def build():
    base = base_dir()
    runs = [load_run(os.path.join(base, r)) for r in RUNS]
    patch_sha = {}
    patch_info = {}  # name -> (sha256, exact size bytes, line count)
    for name, fn in PATCHES.items():
        p = os.path.join(base, "proto", fn)
        raw = open(p, "rb").read()
        patch_sha[name] = hashlib.sha256(raw).hexdigest()
        patch_info[name] = (patch_sha[name], len(raw), raw.count(b"\n"))
    observed_vma = check_vma_claims({r: d["smaps"] for r, d in zip(RUNS, runs)})
    # common commit identity across all runs
    commits = {d["commit"] for d in runs}
    assert len(commits) == 1, commits

    # per run/scenario paired ratios
    stats = {}  # run -> scenario -> ratio name -> gm_ci
    for r, d in zip(RUNS, runs):
        by = d["timed"]
        stats[r] = {}
        for sc in SCENARIOS:
            cols = {k: [] for k in RATIOS}
            for rep in range(1, 13):
                b, x, c, mi = (by[(rep, sc, lb)] for lb in LABELS)
                cols["x_over_b"].append(x["ns_per_op"] / b["ns_per_op"])
                cols["ctl_over_b"].append(c["ns_per_op"] / b["ns_per_op"])
                cols["b_over_mi"].append(b["ns_per_op"] / mi["ns_per_op"])
                cols["x_over_mi"].append(x["ns_per_op"] / mi["ns_per_op"])
                cols["peak_rss_x_over_b"].append(x["peak_rss"] / b["peak_rss"])
            stats[r][sc] = {k: gm_ci(v) for k, v in cols.items()}

    md = ["<!-- generated by p344x_summary.py; do not edit by hand -->", ""]
    # CSV schema (fixed, machine-readable): header + one row per value, every
    # row exactly CSV_COLUMNS wide, emitted via csv.writer (proper quoting/escaping).
    CSV_COLUMNS = ["run", "cpu", "table", "row", "col", "value"]
    csv_rows = [CSV_COLUMNS]

    def csv_row(run, cpu, table, row, col, value):
        r = [str(run), str(cpu), str(table), str(row), str(col), str(value)]
        assert len(r) == len(CSV_COLUMNS), (r, CSV_COLUMNS)
        csv_rows.append(r)
    def write_csv(f):
        w = csv.writer(f, lineterminator="\n")
        w.writerows(csv_rows)

    md.append("P344x G1 judge, 12 paired repetitions, seed 1, scale 1, per-run paired rotation. "
              "Labels: b = production build (vb), x = production with the measurement cfg `p344_uniform_advice` (vx: "
              "the huge-page hint of an ordinary small segment covers the WHOLE raw reservation, not only the usable range), "
              "ctl = the production binary again (noise floor), mi = mimalloc. "
              "Every ratio below names its numerator and denominator explicitly; ratios are geometric means of the "
              "per-repetition ratios with 95% Student-t intervals over the log ratios (11 dof); below 1 the numerator "
              "is faster or smaller. The checksum of all four labels (b, x, ctl, mi) is asserted equal in every repetition.")
    md.extend(["", "Measured provenance (read from the committed run artifacts, not handwritten):", "",
               "| run | git HEAD (machine.txt) | vb sha256 | vx sha256 | host | THP |",
               "|---|---|---|---|---|---|"])
    for r, d in zip(RUNS, runs):
        row = "| %s | %s | %s | %s | %s | %s |" % (r, d["commit"], d["sha"]["vb"], d["sha"]["vx"], d["cpu"], d["thp"])
        md.append(row)
        csv_row(r, d["cpu"], "provenance", "git_head", "value", d["commit"])
        csv_row(r, d["cpu"], "provenance", "status_txt_clean" if d["status_txt"] == "" else "status_txt_dirty",
                "value", d["status_txt"].strip() or "clean (empty git status --short)")
        csv_row(r, d["cpu"], "provenance", "vb_sha256", "value", d["sha"]["vb"])
        csv_row(r, d["cpu"], "provenance", "vx_sha256", "value", d["sha"]["vx"])
        csv_row(r, d["cpu"], "provenance", "thp_enabled", "value", d["thp"])
    md.extend(["", "Prototype patches (SHA-256, exact size and line count computed here from the committed `proto/` files):", ""])
    for name in sorted(patch_sha):
        sha, nbytes, nlines = patch_info[name]
        md.append("- `%s`: `%s`, %d bytes, %d lines" % (name, sha, nbytes, nlines))
        csv_row("all", "all", "patch_sha256", name, "value", sha)
        csv_row("all", "all", "patch_size", name, "value", "%d bytes / %d lines" % (nbytes, nlines))

    for key in RATIOS:
        md.extend(["", RATIO_TITLES[key] + ":", "", "| run | host | " + " | ".join(SCENARIOS) + " |",
                   "|---|---|" + "---:|" * len(SCENARIOS)])
        for r, d in zip(RUNS, runs):
            vals = []
            for sc in SCENARIOS:
                v = fmt(stats[r][sc][key])
                vals.append(v)
                csv_row(r, d["cpu"], "ratio_%s" % key, sc, "gm_ci", v)
            md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))

    md.extend(["", "Full smaps VMA accounting (separate captured runs with `G1_SMAPS_SNAPSHOT=1`, never mixed into the "
               "timed records; arms b/x/mi only, no ctl snapshot, no grow1k snapshot). `total` = all VMAs in the map "
               "(`vma_total_count`), `res` = resident-only VMAs (`vma_count`: VMAs with Rss > 0, per the judge "
               "patch; `top_vmas` is resident-only too). The hg/nh/neither split and the size "
               "buckets use the thresholds fixed on the judge side (`p344_judge_vma_map.patch`: <64 KiB, 64-256 KiB, "
               "256 KiB-2 MiB, 2-4 MiB, 4-8 MiB, >=8 MiB); complete accounting of counts, RSS and anon-huge bytes is "
               "asserted by the script for every snapshot.", ""])
    for sc in SMAPS_SCENARIOS:
        md.extend(["", "### smaps: %s" % sc, "",
                   "| run | arm | total | res | hg | nh | neither | " + " | ".join(BUCKETS) + " |",
                   "|---|---|---:|---:|---:|---:|---:|" + "---:|" * len(BUCKETS)])
        for r, d in zip(RUNS, runs):
            for arm in SMAPS_ARMS:
                s = d["smaps"][(arm, sc)]
                fl, bk = s["vma_flags"], s["vma_size_buckets"]
                vals = [str(s["vma_total_count"]), str(s["vma_count"]),
                        str(fl["hg"]["count"]), str(fl["nh"]["count"]), str(fl["neither"]["count"])]
                vals += [str(bk[b]["count"]) for b in BUCKETS]
                md.append("| %s | %s | %s |" % (r, arm, " | ".join(vals)))
                # one row per smaps count metric; row = scenario/arm, col = metric
                smap_metrics = [("total", s["vma_total_count"]), ("resident", s["vma_count"]),
                                ("hg", fl["hg"]["count"]), ("nh", fl["nh"]["count"]),
                                ("neither", fl["neither"]["count"])]
                smap_metrics += [("bucket_" + b, bk[b]["count"]) for b in BUCKETS]
                for metric, v in smap_metrics:
                    csv_row(r, d["cpu"], "smaps", "%s/%s" % (sc, arm), metric, v)

    # timing assessment: which x/b intervals exclude 1 (computed, then asserted)
    sig = []
    for r in RUNS:
        for sc in SCENARIOS:
            _, lo, hi = stats[r][sc]["x_over_b"]
            if lo > 1.0 or hi < 1.0:
                sig.append("%s %s: %s" % (r, sc, fmt(stats[r][sc]["x_over_b"])))
    # assert the evidence-backed timing/RSS invariants BEFORE reporting them:
    # 1) peak-RSS geometric mean x/b within 0.001 of 1.000 in all 21 cells
    for r in RUNS:
        for sc in SCENARIOS:
            gm, _, _ = stats[r][sc]["peak_rss_x_over_b"]
            assert abs(gm - 1.0) <= RSS_TOL, (r, sc, gm)
    # 2) exactly the three known x/b intervals exclude 1, no others
    got_sig = set()
    for r in RUNS:
        for sc in SCENARIOS:
            _, lo, hi = stats[r][sc]["x_over_b"]
            if lo > 1.0 or hi < 1.0:
                got_sig.add((r, sc))
    assert got_sig == EXPECTED_SIG, sorted(got_sig)
    md.extend(["", "### Timing assessment (x / b)", "",
               "All seven x/b point estimates round to 1.00 in every run, and the peak-RSS "
               "geometric-mean ratio x/b is asserted to lie within 0.001 of 1.000 in each of the "
               "21 run/scenario cells (checked before anything is reported). Most of the 21 x/b "
               "intervals contain 1; the intervals that exclude 1 are asserted to be EXACTLY the "
               "following three cells, and are listed dynamically:", ""])
    if sig:
        for s in sig:
            md.append("- %s (asserted significant cell, no others exist; isolated result, "
                      "not a uniform trend)" % s)
    else:
        md.append("- (none: every interval contains 1)")
    md.extend(["", "Rounding note: in run3 growmix the upper bound of the x/b interval is "
               "strictly below 1 in the underlying data (hence the interval excludes 1), but it "
               "DISPLAYS as `1.000` because the report formats to three decimals; the interval "
               "exclusion is computed on the unrounded value. "
               "Overall the evidence is insufficient for a speedup claim and shows no uniform "
               "trend across scenarios or hosts: **NO-GO as an acceleration**."])

    md.extend(["", "### Key P344 claim: uniform-advice (x) vs base (b) total VMA counts", "",
               "Claimed grow64 660 -> 113, growmix 700 -> 81, regrow 372 -> 65 (`vma_total_count`, b vs x). "
               "The assertion checks every run's observed count against the claimed value within +/-2 and records "
               "the exact observed (b, x) pairs here; the x/b ratio is given with its numerator (x) and "
               "denominator (b) explicit. Observed counts VARY run-to-run (e.g. run1 growmix b is 699, one "
               "below the claimed 700): the tabulated per-run values are the authoritative observations, "
               "not the headline claim.", "",
               "| scenario | claimed (b, x) | run1 (b / x, x/b) | run2 | run3 |", "|---|---|---|---|---|"])
    for sc, (cb, cx) in VMA_CLAIMS.items():
        pairs = ["%d / %d (%.3f)" % (tb, tx, tx / tb) for (tb, tx) in observed_vma[sc]]
        md.append("| %s | %d / %d | %s |" % (sc, cb, cx, " | ".join(pairs)))
        csv_row("all", "all", "vma_claim", sc, "x_over_b",
                "; ".join("%d/%d=%.3f" % (tx, tb, tx / tb) for (tb, tx) in observed_vma[sc]))

    # final CSV sanity: every row (header included) is exactly CSV_COLUMNS wide
    assert all(len(row) == len(CSV_COLUMNS) for row in csv_rows)
    assert len(csv_rows) > 1
    import io
    buf = io.StringIO()
    write_csv(buf)
    csv_text = buf.getvalue()

    md.extend(["", "### Identity assertions enforced before anything is reported", "",
               "- data shape: exactly 12 reps x 7 scenarios (grow64, grow1k, growmix, regrow, wild, phase, large) "
               "x 4 labels (b, x, ctl, mi) per run, no duplicates;",
               "- identity fields: arm matches the label (b/ctl/x -> sefer, mi -> mi), seed 1, scale 1, the fixed "
               "per-scenario op count, `smaps_errors` = 0, in every record;",
               "- checksum equality across all four labels in every (rep, scenario) pair;",
               "- smaps: hg + nh + neither counts = total = bucket-count sum, RSS sums and anon-huge sums complete "
               "per snapshot, resident count <= total count, every displayed count/RSS field is a "
               "nonnegative integer, and the hg/nh/neither classification plus all VmFlags-derived "
               "size buckets are taken verbatim from the judge patch output;",
               "- claimed x vs b total VMA pairs (grow64 660/113, growmix 700/81, regrow 372/65) present within +/-2 "
               "in every run (exact values tabulated above);",
               "- direction invariants, exact with no tolerance: in every run of every growth scenario "
               "(grow64, growmix, regrow) the x arm has strictly fewer TOTAL VMAs and strictly fewer "
               "4-8 MiB bucket VMAs than b;",
               "- timing/RSS invariants, asserted before anything is reported: the peak-RSS "
               "geometric-mean ratio x/b lies within 0.001 of 1.000 in each of the 21 "
               "run/scenario cells, and the only x/b 95% intervals excluding 1 are exactly "
               "run2 grow1k, run3 growmix and run3 regrow (the run3 growmix upper bound is "
               "strictly below 1 unrounded though it displays as 1.000);",
               "- commit identity: the git HEAD line is present in every machine.txt and the same commit "
               "is common to run1..3; `status.txt` (git status --short) is empty (clean worktree) in every run."])
    md.extend(["", "### Limitations", "",
               "- `thp_hinted` is 0 in every timed record of every arm; the uniform-advice effect is a per-VMA "
               "policy change visible in the smaps accounting and RSS, not in that counter.",
               "- The smaps snapshots are separate captured runs, not the timed repetitions; counts vary slightly "
               "between runs (address-space layout), hence the +/-2 tolerance on the claimed totals.",
               "- No ctl smaps snapshot and no grow1k smaps snapshot exist in the artifacts.",
               "- The binary SHA-256s differ between runs (each run rebuilt vb/vx; run1 and run3 share the same vx)."])
    return "\n".join(md) + "\n", csv_text


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args()
    md, csv_text = build()
    pm = os.path.join(base_dir(), "p344x_summary.md")
    pc = os.path.join(base_dir(), "p344x_summary.csv")
    if a.write:
        with open(pm, "w", encoding="utf-8", newline="\n") as f:
            f.write(md)
        with open(pc, "w", encoding="utf-8", newline="") as f:
            f.write(csv_text)
        print("wrote", pm, pc)
        return 0
    ok = open(pm, encoding="utf-8", newline="").read() == md and open(pc, encoding="utf-8", newline="").read() == csv_text
    print("check:", "identical" if ok else "DIFFERENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
