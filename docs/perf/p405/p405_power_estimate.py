#!/usr/bin/env python3
"""P405 realloc-time slot power estimate (task #364, planning estimate).

Rough statistical planning estimate for the P405 paired timing slot, derived
from the merged P366 raw records under ``docs/perf/p366/results/`` (five JSON
records per cell, nine cells = three scenarios x three arms). This is a
PLANNING estimate only:

  - each of the nine P366 cells ran on a DIFFERENT host; the per-cell SDs are
    within-cell SDs measured on one host each, and NOTHING in this script
    pools cross-cell time means or ratios (hosts differ, so cross-cell
    comparisons of means or point ratios are invalid and are not made);
  - the paired SD estimates below assume, explicitly conservatively,
    INDEPENDENCE of the two arms' log SDs when the arms actually run paired
    on one host: sd_pair = sqrt(sd_a^2 + sd_b^2). Real same-host paired
    variability may be lower (positive correlation) or higher; the actual
    n=40 slot evaluation is authoritative;
  - log sd(ns_per_op) equals log sd(realloc_wall_ns) exactly when ops is
    constant within a cell (it is: 18 for the x2 cells, 34 for x1.25), and
    the two are computed and reported separately anyway.

Half-widths are h(n) = tcrit(n) * sd_pair / sqrt(n) with the EXACT two-sided
95% Student-t critical values tcrit(30)=2.045230 (df 29), tcrit(40)=2.022691
(df 39), tcrit(50)=2.009575 (df 49) — asserted verbatim below. SD confidence
intervals use chi-square quantiles with df = 4 (5 records/cell), implemented
in stdlib only (regularized incomplete gamma + bisection on the CDF).

Duration estimate: per scenario, n=40 timed chains use n x (sum of the three
arms' per-cell mean realloc_wall_ns) of TIMED WORK, plus three smoke timed
chains (one per arm). This is a workload-timer aggregate only: the three arm
means come from three different hosts and are summed ONLY as a resource
estimate, never as an effect estimate. It excludes process startup/telemetry,
checkout, toolchain and build time; P366 does not record per-launch process
startup duration, so full job runtime cannot be predicted from the records.
The slot's 120-minute timeout is retained as generous.

Python 3 stdlib only. Run:
    python -B -I docs/perf/p405/p405_power_estimate.py \
        --results-dir docs/perf/p366/results

    python -B -I docs/perf/p405/p405_power_estimate.py \
        --results-dir docs/perf/p366/results --check-report \
        docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md

A self-test on synthetic input (embedded, no files written) validates the
parsing/validation logic. Output contains no machine host names or paths.
"""

import argparse
import json
import math
import sys
from pathlib import Path

SCENARIOS = ["realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"]
ARMS = ["sefer", "sefer_rm1", "mi"]
EXPECTED_OPS = {"realloc_x2_cold": 18, "realloc_x2_warm": 18, "realloc_x1p25": 34}

TCRIT = {30: 2.045230, 40: 2.022691, 50: 2.009575}  # exact two-sided 95% t
TCRIT_TEXT = {
    30: "2.045230 (df 29)",
    40: "2.022691 (df 39)",
    50: "2.009575 (df 49)",
}
NS = [30, 40, 50]
CRITERION = 1.10
POINT_RATIOS = [1.00, 1.05, 1.10, 1.30]
DF_SD = 4  # chi-square df for the SD confidence interval (5 records per cell)

FINAL_N = 40
LN_1_10 = math.log(1.10)


def die(msg):
    sys.exit("p405_power_estimate: " + msg)


# --- chi-square quantile via regularized incomplete gamma (stdlib only) ----

def _lower_gamma_series(s, x):
    term = 1.0 / s
    total = term
    k = s
    for _ in range(10000):
        k += 1.0
        term *= x / k
        total += term
        if term < total * 1e-15:
            break
    return total * math.exp(-x + s * math.log(x) - math.lgamma(s))


def _upper_gamma_cf(s, x):
    tiny = 1e-300
    b = x + 1.0 - s
    c = 1.0 / tiny
    d = 1.0 / b if b != 0 else 1.0 / tiny
    h = d
    for i in range(1, 10000):
        an = -i * (i - s)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def gammainc_lower_regularized(s, x):
    if x < 0 or s <= 0:
        die("bad gammainc arguments")
    if x == 0:
        return 0.0
    if x < s + 1.0:
        return _lower_gamma_series(s, x)
    return 1.0 - _upper_gamma_cf(s, x)


def chi2_cdf(x, df):
    return gammainc_lower_regularized(df / 2.0, x / 2.0)


def chi2_ppf(p, df):
    """Chi-square quantile by bisection on the CDF."""
    if not 0.0 < p < 1.0:
        die("chi2_ppf needs 0 < p < 1")
    lo, hi = 0.0, max(df + 10.0 * math.sqrt(df), 1.0)
    while chi2_cdf(hi, df) < p:
        hi *= 2.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if chi2_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --- records ---------------------------------------------------------------

def load_cell(cell_dir, expected_rows, scenario):
    """Read one P366 cell: exactly `expected_rows` JSON-first rows, fail closed."""
    path = cell_dir / "records.jsonl"
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("{"):
                rows.append(json.loads(line))
    if len(rows) != expected_rows:
        die(f"{cell_dir.name}: expected exactly {expected_rows} '{{'}}-first JSON rows, got {len(rows)}")
    for r in rows:
        rc = r.get("realloc_counters") or {}
        wall = rc.get("realloc_wall_ns")
        if not isinstance(wall, (int, float)) or isinstance(wall, bool) or wall <= 0:
            die(f"{cell_dir.name}: bad realloc_wall_ns {wall!r}")
        ops = r.get("ops")
        if not isinstance(ops, (int, float)) or isinstance(ops, bool) or ops <= 0:
            die(f"{cell_dir.name}: bad ops {ops!r}")
        if ops != EXPECTED_OPS[scenario]:
            die(f"{cell_dir.name}: ops must be {EXPECTED_OPS[scenario]} for {scenario}, got {ops!r}")
        rep = r.get("rep")
        if not isinstance(rep, int) or isinstance(rep, bool) or not 1 <= rep <= 5:
            die(f"{cell_dir.name}: rep must be an integer 1..5, got {rep!r}")
        if r.get("scenario") != scenario:
            die(f"{cell_dir.name}: scenario field mismatch")
        if r.get("arm") != cell_dir.name.rsplit("-", 1)[1]:
            die(f"{cell_dir.name}: arm field mismatch")
    ops = {r["ops"] for r in rows}
    if len(ops) != 1:
        die(f"{cell_dir.name}: ops not constant within cell: {sorted(ops)}")
    reps = sorted(r["rep"] for r in rows)
    if reps != [1, 2, 3, 4, 5]:
        die(f"{cell_dir.name}: reps must be exactly 1..5, got {reps}")
    return rows


def log_sd(values):
    return math.sqrt(
        sum((v - sum(values) / len(values)) ** 2 for v in values) / (len(values) - 1)
    )


def sd_ci_ci(value, df):
    """95% CI for an SD given its sample value and chi-square df."""
    lo_q = chi2_ppf(0.025, df)
    hi_q = chi2_ppf(0.975, df)
    return value * math.sqrt(df / hi_q), value * math.sqrt(df / lo_q)


def build_tables(results_dir):
    n_per_cell = 5
    cells = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            name = f"{scenario}-{arm}"
            rows = load_cell(results_dir / name, n_per_cell, scenario)
            lw = [math.log(r["realloc_counters"]["realloc_wall_ns"]) for r in rows]
            lp = [math.log(r["ns_per_op"]) for r in rows]
            cells[name] = {
                "rows": rows,
                "sd_wall": log_sd(lw),
                "sd_nspo": log_sd(lp),
                "mean_wall": sum(math.exp(v) for v in lw) / len(lw),
                "n": n_per_cell,
            }
    return cells, n_per_cell


def fmt(x, nd=4):
    return f"{x:.{nd}f}"


def generate_report(cells, n_per_cell):
    L = []
    L.append("### P405 planning power estimate from the merged P366 raw records")
    L.append("")
    L.append(
        f"Generated by `docs/perf/p405/p405_power_estimate.py` (Python stdlib only, "
        f"`python -B -I`, `--results-dir docs/perf/p366/results`). Rough PLANNING "
        f"estimate from {n_per_cell} records per cell on nine cells "
        f"(three scenarios x three arms). Every cell ran on a different host: "
        f"the SDs below are within-cell same-host SDs, and cross-cell time means "
        f"and ratios are NEVER pooled (hosts differ, so cross-host mean or ratio "
        f"comparison is invalid). Because the arms were not paired across these "
        f"cells, the paired log SD for a pair (a, b) is estimated as "
        f"sqrt(sd_a^2 + sd_b^2), which is an exact decomposition ONLY under "
        f"INDEPENDENCE: with unknown covariance this sqrt-of-sum-of-variances is "
        f"a planning PROXY, conservative (upper-bounding the paired SD) when the "
        f"arm correlation is positive, but NOT guaranteed conservative under "
        f"negative covariance, where it can UNDERestimate the paired SD. Actual "
        f"same-host paired data (the slot's own n=40 records) decides; the n=40 "
        f"slot evaluation is authoritative and this estimate guarantees nothing."
    )
    L.append("")
    L.append(
        "ns_per_op is a SEPARATE judge metric, not realloc_wall_ns divided by "
        "ops (in the raw P366 records ns_per_op differs from "
        "realloc_wall_ns/ops, which the judge reports as ns_per_op_raw), so log "
        "sd(ns_per_op) and log sd(realloc_wall_ns) NEED NOT be equal even when "
        "ops is constant within a cell (ops is constant here: 18 in both x2 "
        "cells, 34 in x1.25). They are computed and reported separately."
    )
    L.append("")
    lo_q, hi_q = chi2_ppf(0.025, DF_SD), chi2_ppf(0.975, DF_SD)
    m_lo, m_hi = math.sqrt(DF_SD / hi_q), math.sqrt(DF_SD / lo_q)
    L.append("**Table 1 -- per-cell sample SD of log(realloc_wall_ns) and of log(ns_per_op), "
             "with chi-square 95% CI (df = 4, five records per cell; the conventional "
             "chi-square SD interval ASSUMES the log measurements are normal). The "
             "intervals are very wide: with df 4 the exact 95% chi-square multipliers "
             f"are sqrt(4/{fmt(hi_q, 7)}) = {fmt(m_lo)} to sqrt(4/{fmt(lo_q, 7)}) = {fmt(m_hi)}, "
             "so the CI spans a factor of about " + fmt(m_hi / m_lo, 2) + " -- "
             "the SD is known only to within roughly a factor of 3 in either "
             "direction, and all derived half-widths inherit this uncertainty):**")
    L.append("")
    L.append("| cell | sd log(wall) | 95% CI | sd log(ns/op) | 95% CI |")
    L.append("|---|---:|---|---:|---|")
    for scenario in SCENARIOS:
        for arm in ARMS:
            c = cells[f"{scenario}-{arm}"]
            wl, wh = sd_ci_ci(c["sd_wall"], DF_SD)
            pl, ph = sd_ci_ci(c["sd_nspo"], DF_SD)
            L.append(
                f"| {scenario}-{arm} | {fmt(c['sd_wall'])} | [{fmt(wl)}; {fmt(wh)}] "
                f"| {fmt(c['sd_nspo'])} | [{fmt(pl)}; {fmt(ph)}] |"
            )
    L.append("")
    L.append("**Table 2 -- paired planning table for ALL THREE scenarios (cold x2 is "
             "informational for time but is included as requested planning data): "
             "paired log SD sqrt(sd_a^2+sd_b^2) (independence proxy), 95% half-width "
             "h(n) = tcrit x sd_pair / sqrt(n) with the exact two-sided 95% "
             "Student-t critical values tcrit(30)=2.045230 (df 29), tcrit(40)=2.022691 "
             "(df 39), tcrit(50)=2.009575 (df 49); the largest observed point ratio "
             "that could still meet the owner criterion (upper bound <= 1.10), i.e. "
             "1.10/exp(h40); and the upper bound exp(h) for assumed point ratios "
             "1.00/1.05/1.10/1.30. The criterion applies ONLY to realloc_x2_warm and "
             "realloc_x1p25 sefer/mi; cold x2 rows are informational:**")
    L.append("")
    L.append("| scenario | pair | sd_pair | h30 | h40 | h50 | max point meeting upper<=1.10 (h40) | upper@1.00 (h40) | upper@1.05 (h40) | upper@1.10 (h40) | upper@1.30 (h40) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for scenario in SCENARIOS:
        for a, b in (("sefer", "mi"), ("sefer_rm1", "mi"), ("sefer_rm1", "sefer")):
            ca = cells[f"{scenario}-{a}"]
            cb = cells[f"{scenario}-{b}"]
            sd_pair = math.hypot(ca["sd_wall"], cb["sd_wall"])
            h = {n: TCRIT[n] * sd_pair / math.sqrt(n) for n in NS}
            L.append(
                f"| {scenario} | {a}/{b} | {fmt(sd_pair)} | {fmt(h[30])} | {fmt(h[40])} | "
                f"{fmt(h[50])} | {fmt(CRITERION / math.exp(h[40]))} | "
                f"{fmt(math.exp(h[40]))} | {fmt(1.05 * math.exp(h[40]))} | "
                f"{fmt(1.10 * math.exp(h[40]))} | {fmt(1.30 * math.exp(h[40]))} |"
            )
    L.append("")
    L.append("**Table 3 -- workload-timer aggregate for the retimed slot (resource estimate "
             "only, NOT an effect estimate): per scenario, the sum of the three arms' "
             "per-cell mean `realloc_wall_ns` (three different hosts; summed ONLY as a "
             "timed-work resource estimate, never pooled as a mean comparison), the n=40 "
             "timed-work total 40 x that sum, plus three smoke timed chains (one per arm). "
             "This covers the TIMED REGION only: it excludes process startup/telemetry, "
             "checkout, toolchain and build; P366 does not record per-launch process "
             "startup duration, so the full job runtime cannot be accurately predicted "
             "from the records. The slot's 120-minute timeout is retained as generous "
             "for exactly this reason:**")
    L.append("")
    L.append("| scenario | sum of arm mean realloc_wall_ns (s) | n=40 timed chains (s) | + 3 smokes (s) | timed-work total (s) |")
    L.append("|---|---:|---:|---:|---:|")
    for scenario in SCENARIOS:
        s = sum(cells[f"{scenario}-{arm}"]["mean_wall"] for arm in ARMS) / 1e9
        smoke = sum(cells[f"{scenario}-{arm}"]["mean_wall"] for arm in ARMS) / 1e9
        L.append(f"| {scenario} | {fmt(s, 3)} | {fmt(FINAL_N * s, 3)} | {fmt(smoke, 3)} | {fmt(FINAL_N * s + smoke, 3)} |")
    L.append("")
    L.append(
        f"**Slot choice: n = {FINAL_N} paired repetitions (df = 39, tcrit = "
        f"{TCRIT_TEXT[FINAL_N]}).** Justification: on the decision-critical "
        f"`realloc_x2_warm` `sefer`/`mi` pair, h30 = "
        f"{fmt(TCRIT[30] * math.hypot(cells['realloc_x2_warm-sefer']['sd_wall'], cells['realloc_x2_warm-mi']['sd_wall']) / math.sqrt(30))} "
        f"exceeds ln(1.10) = {fmt(LN_1_10)}, while h40 = "
        f"{fmt(TCRIT[40] * math.hypot(cells['realloc_x2_warm-sefer']['sd_wall'], cells['realloc_x2_warm-mi']['sd_wall']) / math.sqrt(40))} "
        f"falls below it (assuming an observed point ratio of 1.0, the upper bound "
        f"would then be ~{fmt(math.exp(TCRIT[40] * math.hypot(cells['realloc_x2_warm-sefer']['sd_wall'], cells['realloc_x2_warm-mi']['sd_wall']) / math.sqrt(40)))}). "
        f"This is NOT enough to assure the criterion when the true point ratio is "
        f"around 1.05 (upper ~1.05 x exp(h40)), and n=50 still does not guarantee "
        f"it: the criterion is upper CI <= 1.10, decided by the slot's own data."
    )
    L.append("")
    L.append(
        "All figures above are a rough planning estimate based on only 5 records "
        "per cell, each cell on a different host; actual same-host paired "
        "variability may be lower or higher. The n=40 slot evaluation is "
        "authoritative. Owner criteria are unchanged."
    )
    return "\n".join(L) + "\n"


# --- self-test on synthetic input ------------------------------------------

def self_test():
    """Synthetic records: 5 reps x 9 cells; ns_per_op scatter differs from wall."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        walls_by = {
            "sefer": [100.0, 100.5, 101.0, 101.5, 102.0],
            "sefer_rm1": [105.0, 105.5, 106.0, 106.5, 107.0],
            "mi": [110.0, 110.5, 111.0, 111.5, 112.0],
        }
        nspo_by = {
            "sefer": [50.0, 54.0, 48.0, 56.0, 51.0],
            "sefer_rm1": [52.0, 55.0, 49.0, 58.0, 53.0],
            "mi": [55.0, 53.0, 47.0, 60.0, 49.0],
        }
        for scenario in SCENARIOS:
            for arm, walls in walls_by.items():
                name = f"{scenario}-{arm}"
                d = Path(td) / name
                d.mkdir(parents=True)
                with open(d / "records.jsonl", "w", encoding="utf-8", newline="\n") as f:
                    for k, (w, nspo) in enumerate(zip(walls, nspo_by[arm]), start=1):
                        f.write(json.dumps({
                            "rep": k,
                            "scenario": scenario,
                            "arm": arm,
                            "ops": EXPECTED_OPS[scenario],
                            # DELIBERATELY different scatter from realloc_wall_ns:
                            # ns_per_op is a separate judge metric and its log SD
                            # must be computed (and tested) independently.
                            "ns_per_op": nspo,
                            "realloc_counters": {"realloc_wall_ns": w},
                        }) + "\n")
            rows = load_cell(Path(td) / f"{scenario}-sefer", 5, scenario)
            assert all(r["realloc_counters"]["realloc_wall_ns"] > 0 for r in rows)
        cells, npc = build_tables(Path(td))
        lw = [math.log(v) for v in walls_by["sefer"]]
        lp = [math.log(v) for v in nspo_by["sefer"]]
        expect_sd_wall = log_sd(lw)
        expect_sd_nspo = log_sd(lp)
        assert expect_sd_nspo != expect_sd_wall
        assert abs(cells["realloc_x2_warm-sefer"]["sd_wall"] - expect_sd_wall) < 1e-12
        # ns_per_op scatter differs from wall scatter: separate metric, separate SD.
        assert abs(cells["realloc_x2_warm-sefer"]["sd_nspo"] - expect_sd_nspo) < 1e-12
        assert cells["realloc_x2_warm-sefer"]["sd_nspo"] != cells["realloc_x2_warm-sefer"]["sd_wall"]
    # chi-square quantiles: known values
    assert abs(chi2_ppf(0.975, 4) - 11.14328682871766) < 1e-6, chi2_ppf(0.975, 4)
    assert abs(chi2_ppf(0.025, 4) - 0.4844185574310) < 1e-6, chi2_ppf(0.025, 4)
    # exact tcrit numbers must be asserted verbatim
    assert TCRIT[30] == 2.045230
    assert TCRIT[40] == 2.022691
    assert TCRIT[50] == 2.009575
    # one wrong count fails closed
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "realloc_x2_cold-sefer"
        d.mkdir(parents=True)
        with open(d / "records.jsonl", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"rep": 1, "scenario": "realloc_x2_cold", "arm": "sefer",
                                "ops": 18, "ns_per_op": 1.0,
                                "realloc_counters": {"realloc_wall_ns": 5}}) + "\n")
        try:
            load_cell(Path(td) / "realloc_x2_cold-sefer", 5, "realloc_x2_cold")
        except SystemExit:
            pass
        else:
            die("self-test: wrong row count did not fail closed")
    # bad ops and bad rep fail closed
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "realloc_x1p25-sefer"
        d.mkdir(parents=True)
        with open(d / "records.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for k in range(1, 6):
                f.write(json.dumps({"rep": k, "scenario": "realloc_x1p25", "arm": "sefer",
                                    "ops": 18 if k == 3 else 34, "ns_per_op": 1.0,
                                    "realloc_counters": {"realloc_wall_ns": 5}}) + "\n")
        try:
            load_cell(Path(td) / "realloc_x1p25-sefer", 5, "realloc_x1p25")
        except SystemExit:
            pass
        else:
            die("self-test: unexpected per-scenario ops did not fail closed")
    print("self-test ok", file=sys.stderr)


def check_report(text):
    """Verify byte identity of the generated section in a report."""
    begin = "<!-- BEGIN GENERATED P405 POWER ESTIMATE (docs/perf/p405/p405_power_estimate.py, verbatim) -->\n"
    end = "<!-- END GENERATED P405 POWER ESTIMATE -->\n"
    i = text.find(begin)
    j = text.find(end)
    if i < 0 or j < 0 or j < i:
        die(f"--check-report: generated markers not found in report")
    embedded = text[i + len(begin):j]
    return embedded, i, j


def main():
    ap = argparse.ArgumentParser(description="P405 power estimate (planning)")
    ap.add_argument("--results-dir", required=True)
    ap.add_argument("--check-report")
    args = ap.parse_args()

    self_test()
    cells, npc = build_tables(Path(args.results_dir))
    block = generate_report(cells, npc)

    if args.check_report:
        with open(args.check_report, encoding="utf-8", newline="") as f:
            text = f.read()
        embedded, _, _ = check_report(text)
        if embedded != block:
            die("--check-report: generated section differs from the script output (byte mismatch)")
        print("check-report ok: generated section byte-identical", file=sys.stderr)
        return 0

    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(block)
    return 0


if __name__ == "__main__":
    sys.exit(main())
