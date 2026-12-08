#!/usr/bin/env python3
"""P345x summary generator/checker (stdlib only, no cargo).

Run from the repository root (root is derived from __file__):

    python -I docs/perf/p345x/p345x_summary.py --write
    python -I docs/perf/p345x/p345x_summary.py --check

--write regenerates p345x_summary.md and p345x_summary.csv from the raw
evidence in p345x/run1..3 and p345x/proto. --check regenerates the same
content in memory and compares byte-for-byte (exit 0 = match, 1 = drift).
The two flags are mutually exclusive.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # docs/perf/p345x
RUN_IDS = {
    "run1": 48024740503,
    "run2": 48024750779,
    "run3": 48024760453,
}
RUNS = list(RUN_IDS)
SCENARIOS = ["grow64", "grow1k", "growmix", "regrow", "wild", "phase", "large"]
LABELS = ["b", "x", "ctl", "mi"]
REPS = 12
SCALES = ["0.03125", "0.25"]
CG_SCENARIOS = ["grow64", "growmix", "regrow"]
TIME_PAIRS = [("x", "b"), ("ctl", "b"), ("b", "mi"), ("x", "mi")]
CALL_FUNCS = ["find_segment_with_free_impl", "refill_magazine_miss"]
MEASUREMENT_HEAD = "146510cd8c7f2f3cfea312f1858897c37bc8c6cc"
EXPECTED_CPUS = {
    "run1": "AMD EPYC 9V74",
    "run2": "Intel(R) Xeon(R) 6975P-C",
    "run3": "AMD EPYC 7763",
}


# ---------------------------------------------------------------- statistics
def student_t_cdf(t, df):
    """CDF of Student-t via the regularized incomplete beta function."""
    x = df / (df + t * t)
    ib = _betainc(df / 2.0, 0.5, x)
    return 1.0 - 0.5 * ib if t > 0 else 0.5 * ib


def _betainc(a, b, x):
    """Regularized incomplete beta I_x(a, b) (continued fraction, NR style)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + \
        a * math.log(x) + b * math.log(1.0 - x)
    front = math.exp(lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def _betacf(a, b, x, itmax=300, eps=3e-16):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < 1e-300:
        d = 1e-300
    d = 1.0 / d
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-300:
            d = 1e-300
        c = 1.0 + aa / c
        if abs(c) < 1e-300:
            c = 1e-300
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-300:
            d = 1e-300
        c = 1.0 + aa / c
        if abs(c) < 1e-300:
            c = 1e-300
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def tcrit_95(df):
    """Two-sided 95% critical value by bisection on the t CDF."""
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if student_t_cdf(mid, df) < 0.975:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def paired_log_ci(ratios):
    """Geometric mean ratio and 95% Student-t CI over paired log ratios."""
    logs = [math.log(r) for r in ratios]
    n = len(logs)
    mean = sum(logs) / n
    var = sum((v - mean) ** 2 for v in logs) / (n - 1)
    half = tcrit_95(n - 1) * math.sqrt(var / n)
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


# ------------------------------------------------------------------ parsing
def load_raw(run):
    rows = {}
    with open(HERE / run / "raw.jsonl", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            key = (d["rep"], d["scenario"], d["label"])
            assert key not in rows, "duplicate row %s in %s" % (key, run)
            for f in ("ns_per_op", "peak_rss", "checksum"):
                assert isinstance(d[f], (int, float)) and d[f] > 0, \
                    "non-positive %s at %s %s" % (f, run, key)
            assert d["ops"] > 0
            rows[key] = d
    assert len(rows) == REPS * len(SCENARIOS) * len(LABELS), \
        "%s: %d rows, expected %d" % (run, len(rows), REPS * len(SCENARIOS) * len(LABELS))
    for rep in range(1, REPS + 1):
        for sc in SCENARIOS:
            ck = {rows[(rep, sc, lab)]["checksum"] for lab in LABELS}
            assert len(ck) == 1, "checksum mismatch at %s rep=%d %s: %s" % (run, rep, sc, ck)
    return rows


def parse_machine(run):
    text = (HERE / run / "machine.txt").read_text(encoding="utf-8")
    head = re.search(r"git HEAD: ([0-9a-f]{40})", text).group(1)
    cpu = re.search(r"cpu: (.+?) \(\d+ logical cores\)", text).group(1)
    thp = re.search(r"THP enabled: (.+)", text).group(1).strip()
    return head, cpu, thp


def parse_ir(run):
    """ir.txt: full-process callgrind instruction counts (startup included)."""
    pat = re.compile(r"^(vb|vx)-(\w+)-s([0-9.]+) ==\d+== Collected : (\d+)$")
    out = {}
    for line in (HERE / run / "ir.txt").read_text(encoding="utf-8").splitlines():
        m = pat.match(line.strip())
        if m:
            out[(m.group(1), m.group(2), m.group(3))] = int(m.group(4))
    for arm in ("vb", "vx"):
        for sc in CG_SCENARIOS:
            for s in SCALES:
                assert (arm, sc, s) in out, "missing ir cell %s %s" % (run, (arm, sc, s))
    return out


def parse_calls(run, arm, sc, scale):
    """calls-*.txt: CALL counts accumulated from callgrind `calls=` lines."""
    want = {f: None for f in CALL_FUNCS}
    path = HERE / run / ("calls-%s-%s-s%s.txt" % (arm, sc, scale))
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\d+) (.+)$", line.strip())
        if not m:
            continue
        n, name = int(m.group(1)), m.group(2)
        for f in want:
            if f in name:
                assert want[f] is None, "duplicate %s in %s" % (f, path)
                want[f] = n
    assert all(v is not None for v in want.values()), "missing function in %s" % path
    return want


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_bin_sha(run):
    out = {}
    for line in (HERE / run / "bin.sha256").read_text(encoding="utf-8").splitlines():
        digest, _, path = line.strip().partition("  ")
        out[path.rsplit("/", 1)[-1]] = digest
    assert set(out) == {"vb", "vx"}
    return out


# --------------------------------------------------------------- computation
def collect():
    data = {}
    csv_rows = []
    md = io.StringIO()
    w = md.write

    cpu_of_run = {}
    for run in RUNS:
        head, cpu, thp = parse_machine(run)
        assert head == MEASUREMENT_HEAD, "%s HEAD %s" % (run, head)
        assert EXPECTED_CPUS[run] in cpu, "%s cpu %s" % (run, cpu)
        assert "[madvise]" in thp and thp.startswith("always [madvise] never"), thp
        cpu_of_run[run] = cpu
        data[run] = {
            "raw": load_raw(run),
            "ir": parse_ir(run),
            "bin": parse_bin_sha(run),
            "calls": {
                (arm, sc, s): parse_calls(run, arm, sc, s)
                for arm in ("vb", "vx") for sc in CG_SCENARIOS for s in SCALES
            },
        }
    assert len({cpu_of_run[r] for r in RUNS}) == 3, "CI hosts are not distinct"

    patch_sha = sha256_file(HERE / "proto" / "p345_neg_cache.patch")
    slot_sha = sha256_file(HERE / "proto" / "p345x_slot.yml")

    # ---- timing / RSS paired ratios ---------------------------------------
    timing = {}   # (run, sc, num, den) -> (geomean, lo, hi)
    rss = {}      # (run, sc) -> (geomean, lo, hi) of x/b RSS ratios
    for run in RUNS:
        raw = data[run]["raw"]
        for sc in SCENARIOS:
            for num, den in TIME_PAIRS:
                ratios = [
                    raw[(rep, sc, num)]["ns_per_op"] / raw[(rep, sc, den)]["ns_per_op"]
                    for rep in range(1, REPS + 1)
                ]
                g, lo, hi = paired_log_ci(ratios)
                timing[(run, sc, num, den)] = (g, lo, hi)
                csv_rows.append({
                    "run": run, "run_id": RUN_IDS[run], "cpu": cpu_of_run[run],
                    "scenario": sc, "scale": "1", "metric": "ns_per_op",
                    "numerator": num, "denominator": den,
                    "numerator_count": "", "denominator_count": "",
                    "value": "%.4f" % g, "ratio": "",
                    "ci95_low": "%.4f" % lo, "ci95_high": "%.4f" % hi,
                })
            ratios = [
                raw[(rep, sc, "x")]["peak_rss"] / raw[(rep, sc, "b")]["peak_rss"]
                for rep in range(1, REPS + 1)
            ]
            g, lo, hi = paired_log_ci(ratios)
            rss[(run, sc)] = (g, lo, hi)
            csv_rows.append({
                "run": run, "run_id": RUN_IDS[run], "cpu": cpu_of_run[run],
                "scenario": sc, "scale": "1", "metric": "peak_rss",
                "numerator": "x", "denominator": "b",
                "numerator_count": "", "denominator_count": "",
                "value": "%.4f" % g, "ratio": "",
                "ci95_low": "%.4f" % lo, "ci95_high": "%.4f" % hi,
            })

    # ---- fact asserts derived from the data --------------------------------
    rss_flat = [round(rss[(run, sc)][0], 3) for run in RUNS for sc in SCENARIOS]
    assert all(v == 1.000 for v in rss_flat), "RSS x/b not exactly 1.000: %s" % rss_flat

    ctl_contains, ctl_exceptions = 0, []
    for run in RUNS:
        for sc in SCENARIOS:
            lo, hi = timing[(run, sc, "ctl", "b")][1:]
            if lo <= 1.0 <= hi:
                ctl_contains += 1
            else:
                ctl_exceptions.append((run, sc, lo, hi))
    # fact assert: exactly the ctl/b cells listed here exclude 1 (all from above
    # their hi being < 1); recomputed from raw data on every run.
    assert ctl_contains == 20 and len(ctl_exceptions) == 1 and \
        ctl_exceptions[0][:2] == ("run1", "growmix") and ctl_exceptions[0][3] < 1.0, \
        "ctl/b CI contains-1 pattern changed: %s" % (ctl_exceptions,)

    def band(num, den):
        below = contains = above = 0
        for run in RUNS:
            for sc in SCENARIOS:
                _, lo, hi = timing[(run, sc, num, den)]
                if hi < 1.0:
                    below += 1
                elif lo > 1.0:
                    above += 1
                else:
                    contains += 1
        return below, contains, above

    x_below, x_contains, x_above = band("x", "b")
    b_mi_below, b_mi_contains, b_mi_above = band("b", "mi")
    x_mi_below, x_mi_contains, x_mi_above = band("x", "mi")

    # fact asserts: ensemble verdict counts recomputed from the Student-t stats
    # must match the published current data exactly.
    assert (x_below, x_contains, x_above) == (5, 16, 0), \
        "x/b ensemble %s != (5, 16, 0)" % ((x_below, x_contains, x_above),)
    assert (b_mi_below, b_mi_contains, b_mi_above) == (3, 1, 17), \
        "b/mi ensemble %s != (3, 1, 17)" % ((b_mi_below, b_mi_contains, b_mi_above),)
    assert (x_mi_below, x_mi_contains, x_mi_above) == (3, 2, 16), \
        "x/mi ensemble %s != (3, 2, 16)" % ((x_mi_below, x_mi_contains, x_mi_above),)

    # numerical guard: tcrit_95 must reproduce the exact reference value for
    # df = 11 (two-sided 95%); guards against a silent regression in the
    # incomplete-beta / continued-fraction math. Also verify the CDF at the
    # critical value round-trips to 0.975.
    _tc = tcrit_95(11)
    assert abs(_tc - 2.200985160082949) <= 1e-8, \
        "tcrit_95(11) = %r, expected 2.200985160082949 (+/-1e-8)" % _tc
    assert abs(student_t_cdf(_tc, 11) - 0.975) <= 1e-12, \
        "student_t_cdf(tcrit_95(11), 11) = %r, expected 0.975" % student_t_cdf(_tc, 11)

    # ---- IR + calls ---------------------------------------------------------
    ir_rows = []
    for run in RUNS:
        for s in SCALES:
            for sc in CG_SCENARIOS:
                vbx = data[run]["ir"][("vb", sc, s)]
                vxx = data[run]["ir"][("vx", sc, s)]
                ratio = vxx / vbx
                ir_rows.append((run, sc, s, vbx, vxx, ratio))
                csv_rows.append({
                    "run": run, "run_id": RUN_IDS[run], "cpu": cpu_of_run[run],
                    "scenario": sc, "scale": s, "metric": "callgrind_instructions",
                    "numerator": "vx", "denominator": "vb",
                    "numerator_count": vxx, "denominator_count": vbx,
                    "value": "", "ratio": "%.4f" % ratio,
                    "ci95_low": "", "ci95_high": "",
                })

    call_rows = []
    for run in RUNS:
        for s in SCALES:
            for sc in CG_SCENARIOS:
                for fn in CALL_FUNCS:
                    vbx = data[run]["calls"][("vb", sc, s)][fn]
                    vxx = data[run]["calls"][("vx", sc, s)][fn]
                    assert vbx > 0, "vb %s zero in %s" % (fn, run)
                    # activation evidence: vx CALL count differs from vb for the
                    # discovery function wherever the negative cache skips work
                    call_rows.append((run, sc, s, fn, vbx, vxx, vxx / vbx))
                    csv_rows.append({
                        "run": run, "run_id": RUN_IDS[run], "cpu": cpu_of_run[run],
                        "scenario": sc, "scale": s, "metric": "callgrind_calls:" + fn,
                        "numerator": "vx", "denominator": "vb",
                        "numerator_count": vxx, "denominator_count": vbx,
                        "value": "", "ratio": "%.4f" % (vxx / vbx),
                        "ci95_low": "", "ci95_high": "",
                    })
    fsf_activations = sum(1 for r in call_rows if r[3] == "find_segment_with_free_impl" and r[5] < r[4])
    assert fsf_activations == 18, "fsf activations %d != 18" % fsf_activations

    # ------------------------------------------------------------- markdown
    w("# P345x summary (generated)\n\n")
    w("Generated by `python -I docs/perf/p345x/p345x_summary.py --write` from the raw\n")
    w("evidence in `docs/perf/p345x/run1..3` and `docs/perf/p345x/proto`. All ratios below\n")
    w("are paired geometric means over the 12 repetitions of the numerator/denominator pair,\n")
    w("with a 95% Student-t interval computed on the log ratios (df = 11).\n\n")
    w("## Provenance\n\n")
    w("| item | value |\n|---|---|\n")
    w("| measurement HEAD | `%s` |\n" % MEASUREMENT_HEAD)
    w("| CI run IDs | run1=%d (host %s), run2=%d (host %s), run3=%d (host %s) |\n" % (
        RUN_IDS["run1"], cpu_of_run["run1"], RUN_IDS["run2"], cpu_of_run["run2"],
        RUN_IDS["run3"], cpu_of_run["run3"]))
    thps = {parse_machine(r)[2] for r in RUNS}
    w("| THP mode | %s (identical on all three CI hosts) |\n" % sorted(thps)[0])
    w("| sha256(proto/p345_neg_cache.patch) | `%s` |\n" % patch_sha)
    w("| sha256(proto/p345x_slot.yml) | `%s` |\n" % slot_sha)
    for run in RUNS:
        b = data[run]["bin"]
        w("| bin.sha256 %s | vb `%s`, vx `%s` |\n" % (run, b["vb"], b["vx"]))
    w("\n")
    w("The slot runs each binary under callgrind as the whole process (`valgrind --tool=callgrind\n")
    w("bin vb grow64 sefer 1 <scale>`), so `ir.txt` counts include startup; the per-function tables\n")
    w("are accumulated `calls=` counts, i.e. CALLs, not instructions or function counts.\n\n")

    w("## Paired time ratios (geomean, 95% CI), numerator/denominator\n\n")
    for num, den in TIME_PAIRS:
        w("### %s/%s ns_per_op\n\n" % (num, den))
        w("| scenario | " + " | ".join(RUNS) + " |\n")
        w("|---|" + "---|" * len(RUNS) + "\n")
        for sc in SCENARIOS:
            cells = []
            for run in RUNS:
                g, lo, hi = timing[(run, sc, num, den)]
                cells.append("%.4f [%.4f, %.4f]" % (g, lo, hi))
            w("| %s | %s |\n" % (sc, " | ".join(cells)))
        w("\n")
    w("Ensemble of the 21 x/b intervals: %d entirely below 1, %d containing 1, %d entirely above 1.\n\n"
      % (x_below, x_contains, x_above))
    w("Ensemble of the 21 b/mi intervals: %d below, %d containing, %d above 1. "
      "x/mi: %d below, %d containing, %d above 1.\n\n"
      % (b_mi_below, b_mi_contains, b_mi_above, x_mi_below, x_mi_contains, x_mi_above))
    if ctl_exceptions:
        w("The ctl/b 95%% interval contains 1 in %d of the 21 (run, scenario) cells (asserted); "
          "the exception is %s/%s, entirely below 1 at [%.4f, %.4f].\n\n"
          % (ctl_contains, ctl_exceptions[0][0], ctl_exceptions[0][1],
             ctl_exceptions[0][2], ctl_exceptions[0][3]))
    else:
        w("The ctl/b 95% interval contains 1 in all 21 (run, scenario) cells (asserted).\n\n")

    w("## Peak RSS ratio, numerator x / denominator b (geomean, 95% CI)\n\n")
    w("| scenario | " + " | ".join(RUNS) + " |\n|---|" + "---|" * len(RUNS) + "\n")
    for sc in SCENARIOS:
        cells = ["%.4f [%.4f, %.4f]" % rss[(run, sc)] for run in RUNS]
        w("| %s | %s |\n" % (sc, " | ".join(cells)))
    w("\nRounded to 3 decimals the x/b RSS geomean is exactly 1.000 in all 21 (run, scenario)\n")
    w("cells (asserted): the negative cache changes no peak RSS.\n\n")

    w("## Callgrind instruction counts, numerator vx / denominator vb\n\n")
    for s in SCALES:
        w("### scale %s (raw vx/vb counts, ratio)\n\n" % s)
        w("| run | scenario | vb instr | vx instr | vx/vb |\n|---|---|---|---|---|\n")
        for run, sc, ss, vbx, vxx, ratio in ir_rows:
            if ss != s:
                continue
            w("| %s | %s | %d | %d | %.4f |\n" % (run, sc, vbx, vxx, ratio))
        w("\n")

    for fn in CALL_FUNCS:
        w("## Callgrind CALL counts: %s (numerator vx / denominator vb)\n\n" % fn)
        for s in SCALES:
            w("### scale %s\n\n" % s)
            w("| run | scenario | vb CALLs | vx CALLs | vx/vb |\n|---|---|---|---|---|\n")
            for run, sc, ss, f, vbx, vxx, ratio in call_rows:
                if ss != s or f != fn:
                    continue
                w("| %s | %s | %d | %d | %.4f |\n" % (run, sc, vbx, vxx, ratio))
            w("\n")
    w("Activation evidence: all 36 vb cells have nonzero CALL counts for both functions; the\n")
    w("CALL counts (not instruction or function counts) show vx reducing `find_segment_with_free_impl`\n")
    w("activations in %d of the 18 vx cells (asserted nonzero parse on both arms).\n\n" % fsf_activations)
    w("## Reproduction\n\n")
    w("```sh\npython -I docs/perf/p345x/p345x_summary.py --write   # regenerate\n")
    w("python -I docs/perf/p345x/p345x_summary.py --check   # verify byte-identical\n```\n")

    return md.getvalue(), csv_rows


def csv_text(rows):
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=[
        "run", "run_id", "cpu", "scenario", "scale", "metric",
        "numerator", "denominator", "numerator_count", "denominator_count",
        "value", "ratio", "ci95_low", "ci95_high"])
    wr.writeheader()
    wr.writerows(rows)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = ap.parse_args()

    md, rows = collect()
    ct = csv_text(rows)
    md_path = HERE / "p345x_summary.md"
    csv_path = HERE / "p345x_summary.csv"

    if args.write:
        md_path.write_text(md, encoding="utf-8", newline="\n")
        csv_path.write_text(ct, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes) and %s (%d rows)"
              % (md_path, len(md.encode("utf-8")), csv_path, len(rows)))
        return 0

    ok = (HERE / "p345x_summary.md").read_bytes().decode("utf-8") == md and \
        (HERE / "p345x_summary.csv").read_bytes().decode("utf-8") == ct
    if ok:
        print("check OK: %s and %s are byte-identical to regenerated content" % (md_path, csv_path))
        return 0
    print("check FAILED: artifacts differ from regenerated content", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
