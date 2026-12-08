#!/usr/bin/env python3
"""P336x cross-run summary: carve-first magazine refill prototype against the base build.

Cargo-free, stdlib only. Reads `run1..3/` raw evidence under docs/perf/p336x/
(raw.jsonl, machine.txt, status.txt, bin.sha256, ir.txt, cg-*.err, fn-*.txt)
and the prototype patch proto/p336_carve_first.patch, and regenerates
p336x_summary.md and p336x_summary.csv in docs/perf/p336x/.

usage (from the repository root):
  python -I docs/perf/p336x/p336x_summary.py --write
  python -I docs/perf/p336x/p336x_summary.py --check
  --write  regenerate the two summary files
  --check  fail (exit 1) unless the committed files equal the regenerated output
"""
import argparse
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
IR_SCENARIOS = ["grow64", "growmix", "regrow"]
RUNS = ["run1", "run2", "run3"]
ARMS = ("b", "x", "ctl", "mi")
FN_DISCOVERY = "find_segment_with_free_impl"
FN_CARVE = "try_carve_batch"
REPS = 12

BASE = os.path.join("docs", "perf", "p336x")
PATCH = os.path.join(BASE, "proto", "p336_carve_first.patch")


def gm_ci(xs):
    ls = [math.log(x) for x in xs]
    n = len(ls)
    assert n == REPS, n
    m = sum(ls) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in ls) / (n - 1))
    h = T975[n - 2] * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt(t):
    return "%.3f [%.3f; %.3f]" % t


def parse_sha256_line(line):
    m = re.match(r"^([0-9a-f]{64})  (.+)$", line.rstrip("\n"))
    assert m, line
    return m.group(1), m.group(2)


def load_run(run_name):
    rd = os.path.join(BASE, run_name)

    # machine / status / binary hashes
    machine = open(os.path.join(rd, "machine.txt"), encoding="utf-8").read().splitlines()
    commit = None
    cpu = None
    for line in machine:
        m = re.match(r"^git HEAD: ([0-9a-f]{40})$", line)
        if m:
            commit = m.group(1)
        if line.startswith("cpu:"):
            m = re.search(r"EPYC (\w+)|Xeon\(R\) (\S+)", line)
            assert m, line
            cpu = "EPYC " + m.group(1) if m.group(1) else "Xeon " + m.group(2)
    assert commit, run_name
    assert cpu, run_name
    assert any(re.match(r"^rustc: rustc \S+", l) for l in machine), run_name
    assert any(l.startswith("THP enabled:") for l in machine), run_name
    thp = next(l for l in machine if l.startswith("THP enabled:")).split(":", 1)[1].strip()
    assert open(os.path.join(rd, "status.txt"), encoding="utf-8").read() == "", run_name + ": dirty worktree"

    bin_hashes = {}
    for line in open(os.path.join(rd, "bin.sha256"), encoding="utf-8"):
        h, p = parse_sha256_line(line)
        bin_hashes[os.path.basename(p)] = h
    assert set(bin_hashes) == {"vb", "vx"}, bin_hashes
    assert bin_hashes["vb"] != bin_hashes["vx"], run_name + ": vb/vx binaries identical"

    # paired rotation
    recs = [json.loads(l) for l in open(os.path.join(rd, "raw.jsonl"), encoding="utf-8") if l.startswith("{")]
    assert len(recs) == REPS * len(SCENARIOS) * len(ARMS), (run_name, len(recs))
    by = {}
    for r in recs:
        key = (r["rep"], r["scenario"], r["label"])
        assert key not in by, (run_name, key)
        by[key] = r
        assert r["arm"] == ("mi" if r["label"] == "mi" else "sefer"), (run_name, key, r["arm"])
        assert r["seed"] == 1 and r["scale"] == 1 and r["smaps_errors"] == 0, (run_name, key)
    reps = sorted({k[0] for k in by})
    assert reps == list(range(1, REPS + 1)), (run_name, reps)

    g1 = {}
    ops = {}
    for sc in SCENARIOS:
        cols = {k: [] for k in ("x/b", "ctl/b", "b/mi", "x/mi", "rss x/b")}
        fx, fb = [], []
        for rep in reps:
            b, x, c, mi = (by[(rep, sc, l)] for l in ARMS)
            # the judge's checksum must agree across all four arms of a pair
            assert b["checksum"] == x["checksum"] == c["checksum"] == mi["checksum"], (run_name, sc, rep)
            assert len({b["ops"], x["ops"], c["ops"], mi["ops"]}) == 1, (run_name, sc, rep)
            ops[sc] = b["ops"]
            cols["x/b"].append(x["ns_per_op"] / b["ns_per_op"])
            cols["ctl/b"].append(c["ns_per_op"] / b["ns_per_op"])
            cols["b/mi"].append(b["ns_per_op"] / mi["ns_per_op"])
            cols["x/mi"].append(x["ns_per_op"] / mi["ns_per_op"])
            cols["rss x/b"].append(x["peak_rss"] / b["peak_rss"])
            fx.append(x["faults"])
            fb.append(b["faults"])
        g1[sc] = ({k: gm_ci(v) for k, v in cols.items()}, (round(sum(fx) / REPS), round(sum(fb) / REPS)))

    # callgrind whole-process instruction counts, cross-checked against cg-*.err
    ir = {}
    for line in open(os.path.join(rd, "ir.txt"), encoding="utf-8"):
        m = re.match(r"^(vb|vx) (\w+) ==\d+== Collected : (\d+)", line)
        assert m, line
        ir[(m.group(1), m.group(2))] = int(m.group(3))
    assert set(ir) == {(v, sc) for v in ("vb", "vx") for sc in IR_SCENARIOS}, ir
    for v in ("vb", "vx"):
        for sc in IR_SCENARIOS:
            err = open(os.path.join(rd, "cg-%s-%s.err" % (v, sc)), encoding="utf-8", errors="replace").read()
            m = re.search(r"^==\d+== Collected : (\d+)$", err, re.M)
            assert m, (run_name, v, sc)
            assert int(m.group(1)) == ir[(v, sc)], (run_name, v, sc)

    # per-function instruction counts from callgrind_annotate (Ir, not call counts)
    fn = {}
    for v in ("vb", "vx"):
        for sc in IR_SCENARIOS:
            table = {}
            for line in open(os.path.join(rd, "fn-%s-%s.txt" % (v, sc)), encoding="utf-8"):
                m = re.match(r"\s*([\d,]+) \(\s*[\d.]+%\)\s+\?\?\?:(.*)$", line.rstrip("\n"))
                assert m, (run_name, v, sc, line)
                name = re.sub(r"\s\[.*$", "", m.group(2)).strip()
                assert name not in table, (run_name, v, sc, name)
                table[name] = int(m.group(1).replace(",", ""))
            fn[(v, sc)] = table
    # annotate keys are fully demangled names; look the short name up as the last path element
    def short_ir(table, fname):
        hits = [v for k, v in table.items() if k.split("::")[-1] == fname]
        assert len(hits) <= 1, (run_name, fname, hits)
        return hits[0] if hits else 0

    for sc in IR_SCENARIOS:
        for v in ("vb", "vx"):
            t = fn[(v, sc)]
            assert short_ir(t, FN_CARVE) > 0, (sc, v)
            if v == "vx":
                # carve-first must not increase the discovery cost of vx
                dsc, dvb = short_ir(t, FN_DISCOVERY), short_ir(fn[("vb", sc)], FN_DISCOVERY)
                assert dsc <= dvb, (sc, dsc, dvb)
                assert short_ir(t, FN_CARVE) > 0 and short_ir(fn[("vb", sc)], FN_CARVE) > 0, (sc,)
    return {"cpu": cpu, "commit": commit, "bin": bin_hashes, "g1": g1, "ir": ir, "fn": fn,
            "ops": ops, "thp": thp}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args()

    assert os.path.isfile(PATCH), "missing " + PATCH
    patch_bytes = open(PATCH, "rb").read()
    patch_sha = hashlib.sha256(patch_bytes).hexdigest()
    assert b"p336_carve_first" in patch_bytes
    patch_lines = patch_bytes.decode("utf-8").count("\n")

    runs = [load_run(r) for r in RUNS]
    commit0 = runs[0]["commit"]
    assert all(r["commit"] == commit0 for r in runs), [r["commit"] for r in runs]
    fn_identical = all(
        runs[0]["fn"][(v, sc)] == runs[i]["fn"][(v, sc)]
        for i in (1, 2) for v in ("vb", "vx") for sc in IR_SCENARIOS)
    assert fn_identical, "per-function callgrind Ir tables differ across runs"
    assert all(r["thp"] == runs[0]["thp"] for r in runs), [r["thp"] for r in runs]

    # (2) benchmark claims must correspond to what the tables actually measure.
    for r, d in zip(RUNS, runs):
        # whole-process callgrind vx/vb ratios (numerator vx, denominator vb)
        for sc, expect in (("grow64", 0.922), ("growmix", 0.953), ("regrow", 0.972)):
            ratio = d["ir"][("vx", sc)] / d["ir"][("vb", sc)]
            assert abs(ratio - expect) <= 0.002, (r, sc, ratio)
        # discovery function Ir per callgrind_annotate listing
        for sc in IR_SCENARIOS:
            tv, tx = d["fn"][("vb", sc)], d["fn"][("vx", sc)]
            dvb = sum(v for k, v in tv.items() if k.split("::")[-1] == FN_DISCOVERY)
            dvx = sum(v for k, v in tx.items() if k.split("::")[-1] == FN_DISCOVERY)
            if sc in ("grow64", "growmix"):
                assert dvb > 0 and FN_DISCOVERY not in {k.split("::")[-1] for k in tx}, (r, sc)
            else:  # regrow
                assert dvb == 309292 and dvx == 8976, (r, sc, dvb, dvx)
        # x/b point/interval direction (within-run 95% intervals)
        for sc, direction in (("grow64", "below"), ("growmix", "run1-unresolved"),
                              ("regrow", "mixed"), ("wild", "above")):
            gm, lo, hi = d["g1"][sc][0]["x/b"]
            if direction == "below":
                assert gm < 1 and hi < 1, (r, sc, gm, lo, hi)
            elif direction == "run1-unresolved":
                if r == "run1":
                    assert lo <= 1 <= hi, (r, sc, gm, lo, hi)  # interval includes 1: no gain claimed
                else:
                    assert gm < 1 and hi < 1, (r, sc, gm, lo, hi)
            elif direction == "mixed":
                # regrow flips sign across runs: point below 1 on run1/run3, above 1 on run2;
                # only run3's interval is wholly below 1, run1/run2 intervals include 1 (unresolved)
                if r == "run1":
                    assert gm < 1 and lo < 1 <= hi, (r, sc, gm, lo, hi)
                elif r == "run2":
                    assert gm > 1 and lo <= 1 < hi, (r, sc, gm, lo, hi)
                else:  # run3
                    assert gm < 1 and hi < 1, (r, sc, gm, lo, hi)
            else:  # above: regresses in every run
                assert gm > 1 and lo > 1, (r, sc, gm, lo, hi)
        # grow1k: x/b gain in every run (point and whole interval below 1)
        gm_g, lo_g, hi_g = d["g1"]["grow1k"][0]["x/b"]
        assert gm_g < 1 and hi_g < 1, (r, "grow1k", gm_g, lo_g, hi_g)
        # peak RSS ratios
        gm_w, lo_w, hi_w = d["g1"]["wild"][0]["rss x/b"]
        assert abs(gm_w - 1.726) <= 0.005, (r, gm_w)
        gm_p, lo_p, hi_p = d["g1"]["phase"][0]["rss x/b"]
        assert abs(gm_p - 1.102) <= 0.002, (r, gm_p)

    md = ["<!-- generated by p336x_summary.py; do not edit by hand -->", "",
          "# P336x — carve-first magazine refill prototype (task #342 prototype, measurement only)", "",
          "P336 judge, 12 paired repetitions per run, seed 1, scale 1, three runs on three CI hosts. "
          "Labels: b = production build (`vb`), x = production plus the measurement-only cfg `p336_carve_first` (`vx`; on a magazine refill "
          "miss the current segment is carved first and the free-block discovery runs only when that yields nothing), "
          "ctl = the production binary again (noise floor), mi = mimalloc. "
          "Each table cell is a geometric mean of the 12 per-repetition paired ratios [95%% Student-t interval over the log ratios]; "
          "below 1 the numerator is faster or smaller (a gain is not claimed where the interval includes 1). "
          "The judge checksum of b, x, ctl and mi is asserted equal in every repetition. "
          "Three runs on three CI hosts, one host per run; THP mode is taken from each host's machine record (all runs: `%s`)."
          % runs[0]["thp"],
          "",
          "Measured commit (all runs): `%s`. Patch hashed from disk: `proto/p336_carve_first.patch` "
          "(%d lines, sha256 `%s`). Patch is not for merging; measurement only." % (commit0, patch_lines, patch_sha), ""]
    csv = ["run,cpu,commit,table,row,col,value"]

    for key, title in (("x/b", "Time ratio x / b (carve-first vs base)"),
                       ("ctl/b", "Time ratio ctl / b (noise floor)"),
                       ("x/mi", "Time ratio x / mi"),
                       ("b/mi", "Time ratio b / mi"),
                       ("rss x/b", "Peak RSS ratio x / b")):
        md.extend(["", "## " + title, "", "| run | host | " + " | ".join(SCENARIOS) + " |",
                   "|---|---|" + "---:|" * len(SCENARIOS)])
        for r, d in zip(RUNS, runs):
            vals = []
            for sc in SCENARIOS:
                v = fmt(d["g1"][sc][0][key])
                vals.append(v)
                csv.append('%s,"%s",%s,g1_%s,%s,gm_ci,"%s"' % (r, d["cpu"], d["commit"],
                            key.replace(" ", "_").replace("/", "_over_"), sc, v))
            md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))

    md.extend(["", "## Mean minor faults per repetition, x / b (numerator / denominator)", "",
               "| run | host | " + " | ".join(SCENARIOS) + " |", "|---|---|" + "---:|" * len(SCENARIOS)])
    for r, d in zip(RUNS, runs):
        vals = []
        for sc in SCENARIOS:
            v = "%d / %d" % d["g1"][sc][1]
            vals.append(v)
            csv.append('%s,"%s",%s,g1_faults,%s,x/b,"%s"' % (r, d["cpu"], d["commit"], sc, v))
        md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))

    md.extend(["", "## Callgrind whole-process instruction counts (scale 0.03125, seed 1; includes start-up)", "",
               "Each cell shows `vb / vx` and `vx` relative to `vb` (numerator vx, denominator vb).", "",
               "| run | host | " + " | ".join(IR_SCENARIOS) + " |", "|---|---|" + "---:|" * len(IR_SCENARIOS)])
    for r, d in zip(RUNS, runs):
        vals = []
        for sc in IR_SCENARIOS:
            b, x = d["ir"][("vb", sc)], d["ir"][("vx", sc)]
            v = "%d / %d (%.3f)" % (b, x, x / b)
            vals.append(v)
            csv.append('%s,"%s",%s,callgrind_ir,%s,b_over_x,"%s"' % (r, d["cpu"], d["commit"], sc, v))
        md.append("| %s | %s | %s |" % (r, d["cpu"], " | ".join(vals)))

    md.extend(["", "## Per-function callgrind Ir (`callgrind_annotate`) — `find_segment_with_free_impl`", "",
               "Ir (instruction counts, NOT call counts) attributed to the free-block discovery function by "
               "`callgrind_annotate`, `vb` / `vx` with `vx` relative to `vb`; `n/a` means the function fell below "
               "the annotate listing threshold (0 shown as `n/a` for vx in the ratio). Deterministic: identical "
               "across run1..run3: %s." % ("yes" if fn_identical else "NO"), "",
               "Limitation: exact discovery invocation counts cannot be recovered from the committed `fn-*.txt` "
               "listings — callgrind_annotate reports per-function Ir only, so this artifact reports Ir only and "
               "no discovery/refill call counts are asserted anywhere.", "",
               "| scenario | vb Ir (all runs) | vx Ir (all runs) | vx / vb |", "|---|---:|---:|---:|"])
    def short_ir0(v, sc):
        return sum(vv for k, vv in runs[0]["fn"][(v, sc)].items() if k.split("::")[-1] == FN_DISCOVERY)

    for sc in IR_SCENARIOS:
        vb, vx = short_ir0("vb", sc), short_ir0("vx", sc)
        ratio = "below threshold" if vx == 0 else "%.3f" % (vx / vb)
        md.append("| %s | %d | %d | %s |" % (sc, vb, vx, ratio))
    for r, d in zip(RUNS, runs):
        for sc in IR_SCENARIOS:
            dvb = sum(v for k, v in d["fn"][("vb", sc)].items() if k.split("::")[-1] == FN_DISCOVERY)
            dvx = sum(v for k, v in d["fn"][("vx", sc)].items() if k.split("::")[-1] == FN_DISCOVERY)
            cvb = sum(v for k, v in d["fn"][("vb", sc)].items() if k.split("::")[-1] == FN_CARVE)
            cvx = sum(v for k, v in d["fn"][("vx", sc)].items() if k.split("::")[-1] == FN_CARVE)
            csv.append('%s,"%s",%s,fn_ir,%s,discovery_ir_vb,Ir,%d' % (r, d["cpu"], d["commit"], sc, dvb))
            csv.append('%s,"%s",%s,fn_ir,%s,discovery_ir_vx,Ir,%d' % (r, d["cpu"], d["commit"], sc, dvx))
            csv.append('%s,"%s",%s,fn_ir,%s,carve_ir_vb,Ir,%d' % (r, d["cpu"], d["commit"], sc, cvb))
            csv.append('%s,"%s",%s,fn_ir,%s,carve_ir_vx,Ir,%d' % (r, d["cpu"], d["commit"], sc, cvx))
    md.extend(["", "### `try_carve_batch` Ir for comparison", "",
               "| scenario | vb Ir (all runs) | vx Ir (all runs) |", "|---|---:|---:|"])
    for sc in IR_SCENARIOS:
        cb = sum(vv for k, vv in runs[0]["fn"][("vb", sc)].items() if k.split("::")[-1] == FN_CARVE)
        cv = sum(vv for k, vv in runs[0]["fn"][("vx", sc)].items() if k.split("::")[-1] == FN_CARVE)
        md.append("| %s | %d | %d |" % (sc, cb, cv))
    md.extend(["", "`find_segment_with_free_impl` Ir collapses under vx (grow64 and growmix: below the "
                  "annotate listing threshold, i.e. not listed at all; regrow: vb 309,292 → vx 8,976, a 97% "
                  "reduction, numerator vx, denominator vb, in Ir — not in call counts, which are not recorded), "
                  "consistent with skipping the discovery pass on carve hits. The "
                  "`try_carve_batch` Ir itself is not identical between the binaries "
                  "(e.g. regrow: vb 781,726 vs vx 855,819), so the carve path is not cost-free; the net effect "
                  "is visible in the whole-process totals above."])

    md.extend(["", "## Recorded binary hashes (from `bin.sha256`, per run)", "",
               "| run | vb sha256 | vx sha256 |", "|---|---|---|"])
    for r, d in zip(RUNS, runs):
        md.append("| %s | `%s` | `%s` |" % (r, d["bin"]["vb"], d["bin"]["vx"]))
        csv.append('%s,"%s",%s,bin_sha256,vb,sha256,"%s"' % (r, d["cpu"], d["commit"], d["bin"]["vb"]))
        csv.append('%s,"%s",%s,bin_sha256,vx,sha256,"%s"' % (r, d["cpu"], d["commit"], d["bin"]["vx"]))

    md.extend(["", "## Reading of the evidence", "",
               "- The carve-first prototype is not a general speedup: the x/b point estimate is below 1 on "
                 "`grow64`, `grow1k` and `growmix` in all runs, but only where the whole interval is below 1 is a gain "
                 "claimed (growmix run1's interval includes 1, so no gain is claimed there); it regresses on `wild` "
                 "(x/b ≈ 1.03–1.08, above the ctl/b noise floor) and `large` in runs 2–3; where an x/b "
                 "interval crosses 1 the result is not resolved at 12 reps.",
               "- Peak RSS: x/b is 1.00 on grow64/grow1k/growmix, ≈1.004 on regrow and ≈1.102 on phase (numerator x, "
                 "denominator b), but ≈1.726 on `wild` in all three runs — the prototype trades memory for speed on that scenario.",
               "- Callgrind total Ir of vx is below vb in all three scenarios (see the table above), consistent "
                 "with skipping the discovery pass on carve hits.",
               "- Discovery (`find_segment_with_free_impl`) Ir drops sharply or disappears under vx (grow64 and "
                 "growmix: not listed under vx at all; regrow: vb 309,292 → vx 8,976 Ir, 97% reduction with "
                 "numerator vx and denominator vb), while the whole-process Ir of vx is lower in every scenario "
                 "(vx/vb ≈ 0.922 grow64, 0.953 growmix, 0.972 regrow); `try_carve_batch` Ir itself "
                 "shifts slightly between the binaries (see its table), so the win is dominated by not running "
                 "discovery, not by cheaper carving. These are Ir figures only: exact discovery/refill invocation "
                 "counts are not recorded in the committed artifacts and are not claimed.",
               "- Timing direction: grow64 x/b is below 1 with the whole 95% interval below 1 in every run; "
                 "growmix is below 1 with the interval below 1 in run2/run3 but its run1 interval includes 1, "
                 "so no gain is claimed there; regrow's x/b point sits on both sides of 1 across runs, so no "
                 "timing gain or regression is claimed; wild is above 1 with the interval above 1 in every run.",
               "- The two binaries differ per run (sha256 above); callgrind per-function tables are identical "
                 "across the three runs (deterministic), while the timed rotation is not pooled across runs: "
                 "every interval is within-run only.",
               "- Limitations: measurement-only cfg (not for merging); manual dispatch; single seed, scale 1; "
                 "per-function numbers are Ir, not call counts — exact discovery invocation counts cannot be "
                 "recovered from the committed `fn-*.txt` annotate listings (Ir only), so refill/discovery "
                 "evidence is cross-referenced as Ir without asserting a count; vx/vb binaries were built from "
                 "the same tree with different RUSTFLAGS cfg, so hashes differ per run."])

    md_text = "\n".join(md) + "\n"
    csv_text = "\n".join(csv) + "\n"

    pm = os.path.join(BASE, "p336x_summary.md")
    pc = os.path.join(BASE, "p336x_summary.csv")
    if a.write:
        with open(pm, "w", encoding="utf-8", newline="\n") as f:
            f.write(md_text)
        with open(pc, "w", encoding="utf-8", newline="\n") as f:
            f.write(csv_text)
        print("wrote", pm, pc)
        return 0
    ok = open(pm, encoding="utf-8", newline="").read() == md_text and \
        open(pc, encoding="utf-8", newline="").read() == csv_text
    print("check:", "identical" if ok else "DIFFERENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
