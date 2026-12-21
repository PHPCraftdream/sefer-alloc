#!/usr/bin/env python3
"""P624 order audit for the P617 v2 balanced-order CPU-oracle slot design.

Recomputes, from the committed archives ONLY (no external paths, no network,
no file writes), every data-derived number quoted in
docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md:

  - P617 arm-order balance (order.txt) and the p601 ABBA rotation candidate
  - P617 Job W and Job R order-split and order-balanced estimates
  - P617 Job R adequacy at R=512 and the chosen R=1024
  - P609 warm rotation facts (position-normalized GM, order splits, medians)
  - P615 ABBA anchor split and control-anchor pass/fail
  - normalized CPU class table over the 21 archived P609/P615/P617 jobs
    (Revision 2 rule; no cap probabilities)
  - P617 storage sizes from manifest.sha256.json

Estimator: paired geometric mean of per-rep log ratios with a two-sided
Student-t 95% interval, df = n - 1. The critical value is computed from the
regularized incomplete beta function (continued fraction + bisection), so no
SciPy or external dependency is needed. df=79 gives 1.99045, df=19 gives
2.093024.

pair_split(by, order, num, den, reps=80) returns a dict with n_later,
gm_later, n_earlier, gm_earlier, gm_all and balanced, plus ci_later,
ci_earlier and ci_all as (gm, lo, hi) tuples from geom_ci(). "later" means
num's block position is greater than den's block position on that rep.

Run with: python -B -I -X utf8 docs/perf/p624/p624_order_audit.py --check
Default mode prints the same canonical section lines and the final PASS line;
--check / --selftest run every assertion and fail non-zero on any mismatch.
"""

import argparse
import gzip
import json
import math
import re
import statistics
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P617_RESULTS = ROOT / "docs" / "perf" / "p617" / "results"
P609_RESULTS = ROOT / "docs" / "perf" / "p609" / "results"
P615_RESULTS = ROOT / "docs" / "perf" / "p615" / "results"

P617_RUNS = ("run2", "rep1", "rep2")
P617_JOBS = ("warm", "repeat")
P615_RUNS = ("run1", "run2", "run3")
P615_SCENARIOS = ("large_dense", "large", "wild", "phase")

P617_ARMS = ("sefer", "sefer_control", "sefer_rmmin1", "sefer_hpbmin1", "mi")
P609_ARMS = ("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mi")
P609_PAIRS = (
    ("sefer_rmmin1", "sefer"),
    ("sefer_hpbmin1", "sefer"),
    ("sefer", "mi"),
    ("sefer_hpbmin1", "mi"),
)
P617_KEY_PAIRS = (
    ("sefer_control", "sefer"),
    ("sefer_hpbmin1", "sefer"),
    ("sefer", "mi"),
    ("sefer_hpbmin1", "mi"),
)

REPS_80 = 80
REPS_20 = 20
R_BASE_REPEAT = 512
R_CHOSEN = 1024

EXPECTED_CPU_COUNTS = {
    "INTEL(R) XEON(R) PLATINUM 8573C": 7,
    "AMD EPYC 7763 64-Core Processor": 6,
    "AMD EPYC 9V74 80-Core Processor": 3,
    "Intel(R) Xeon(R) 6973P-C": 2,
    "Intel(R) Xeon(R) 6975P-C": 2,
    "AMD EPYC 9V45 96-Core Processor": 1,
}

# --------------------------------------------------------------- estimator
_TCRIT_CACHE = {}


def _betacf(a, b, x):
    """Continued fraction for the incomplete beta function."""
    max_iter, eps, fpmin = 200, 3.0e-14, 1.0e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betai(a, b, x):
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def tcrit_975(df):
    """Two-sided Student-t critical value for 95% with df degrees of freedom."""
    if df < 1:
        raise ValueError("degrees of freedom must be >= 1")
    if df in _TCRIT_CACHE:
        return _TCRIT_CACHE[df]
    # CDF(t) = 1 - 0.5 * I_{df/(df+t^2)}(df/2, 1/2); CDF(t) = 0.975
    # is equivalent to I_x(df/2, 1/2) = 0.05 with x = df/(df+t^2).
    lo, hi = 0.0, 100.0
    for _ in range(120):
        mid = (lo + hi) / 2.0
        if _betai(df / 2.0, 0.5, df / (df + mid * mid)) > 0.05:
            lo = mid
        else:
            hi = mid
    value = (lo + hi) / 2.0
    _TCRIT_CACHE[df] = value
    return value


def gm(vals):
    vals = list(vals)
    if not vals:
        raise ValueError("geometric mean of empty sequence")
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def geom_ci(vals):
    """Return (gm, lo, hi): geometric mean and Student-t 95% interval."""
    vals = list(vals)
    if not vals:
        raise ValueError("geometric CI of empty sequence")
    logs = [math.log(v) for v in vals]
    n = len(logs)
    mean_log = sum(logs) / n
    if n == 1:
        g = math.exp(mean_log)
        return (g, g, g)
    half = tcrit_975(n - 1) * statistics.stdev(logs) / math.sqrt(n)
    return (math.exp(mean_log), math.exp(mean_log - half), math.exp(mean_log + half))


def _lookup(by, rep, arm):
    if (rep, arm) in by:
        return by[(rep, arm)]
    if (arm, rep) in by:
        return by[(arm, rep)]
    if arm in by and isinstance(by[arm], dict) and rep in by[arm]:
        return by[arm][rep]
    if rep in by and isinstance(by[rep], dict) and arm in by[rep]:
        return by[rep][arm]
    raise KeyError((rep, arm))


def _metric(record, field="ns_per_op"):
    return float(record[field]) if isinstance(record, dict) else float(record)


def _position(order, rep, label):
    row = order[rep]
    if isinstance(row, dict):
        return int(row[label])
    return list(row).index(label) + 1


def pair_split(by, order, num, den, reps=80, field="ns_per_op"):
    """Paired log-ratio GM split by relative block position (later/earlier).

    order[rep] is either {label: block_position} or a sequence of labels in
    block order. by[(rep, arm)] is a record dict (field ns_per_op by default)
    or a number. later = reps where pos(num) > pos(den); earlier = reps where
    pos(num) < pos(den); balanced = exp((mean log later + mean log earlier)/2).
    """
    later, earlier, all_ratios = [], [], []
    for rep in range(1, reps + 1):
        p_num = _position(order, rep, num)
        p_den = _position(order, rep, den)
        if p_num == p_den:
            raise ValueError("arms %s and %s share a position at rep %d" % (num, den, rep))
        ratio = _metric(_lookup(by, rep, num), field) / _metric(_lookup(by, rep, den), field)
        all_ratios.append(ratio)
        if p_num > p_den:
            later.append(ratio)
        else:
            earlier.append(ratio)
    assert later, "no reps where %s is later than %s" % (num, den)
    assert earlier, "no reps where %s is earlier than %s" % (num, den)
    mean_later = sum(math.log(v) for v in later) / len(later)
    mean_earlier = sum(math.log(v) for v in earlier) / len(earlier)
    return {
        "n_later": len(later),
        "gm_later": gm(later),
        "ci_later": geom_ci(later),
        "n_earlier": len(earlier),
        "gm_earlier": gm(earlier),
        "ci_earlier": geom_ci(earlier),
        "n_all": len(all_ratios),
        "gm_all": gm(all_ratios),
        "ci_all": geom_ci(all_ratios),
        "balanced": math.exp((mean_later + mean_earlier) / 2.0),
    }

# ----------------------------------------------------------------- loaders
def _read_tar_members(path, wanted):
    found = {}
    with tarfile.open(path, "r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            base = member.name.rsplit("/", 1)[-1]
            if base in wanted:
                handle = tf.extractfile(member)
                assert handle is not None
                found[base] = handle.read().decode("utf-8")
    for name in wanted:
        assert name in found, "missing member %s in %s" % (name, path.name)
    return found


def load_p617(run, job):
    path = P617_RESULTS / ("p617-%s-%s.tar.gz" % (run, job))
    members = _read_tar_members(path, ("raw.jsonl", "order.txt", "machine.txt"))
    rows = [json.loads(line) for line in members["raw.jsonl"].splitlines() if line.strip()]
    order, order_lines = {}, 0
    for line in members["order.txt"].splitlines():
        if not line.strip():
            continue
        parts = line.strip().split("\t")
        assert len(parts) == 4 and parts[0] == "timing", "bad order line: %r" % (line,)
        order.setdefault(int(parts[1]), {})[parts[3]] = int(parts[2])
        order_lines += 1
    by = {(row["rep"], row["arm"]): row for row in rows}
    assert len(rows) == 400 and len(by) == 400 and order_lines == 400
    assert set(order) == set(range(1, REPS_80 + 1))
    for rep in range(1, REPS_80 + 1):
        assert set(order[rep]) == set(P617_ARMS)
        assert set(order[rep].values()) == {1, 2, 3, 4, 5}
    return {"rows": rows, "order": order, "by": by, "machine": members["machine.txt"]}


def load_p615(run, scenario):
    path = P615_RESULTS / ("p615-%s-%s.tar.gz" % (run, scenario))
    members = _read_tar_members(path, ("clean.jsonl", "clean_order.txt", "host.txt"))
    rows = [json.loads(line) for line in members["clean.jsonl"].splitlines() if line.strip()]
    order = {}
    for line in members["clean_order.txt"].splitlines():
        if not line.strip():
            continue
        parts = line.split()
        labels = parts[1:]
        assert len(labels) == 7, "bad clean_order line: %r" % (line,)
        order[int(parts[0])] = {label: idx + 1 for idx, label in enumerate(labels)}
    by = {(row["rep"], row["slot_arm"]): row for row in rows}
    assert len(rows) == 140 and len(by) == 140
    assert set(order) == set(range(1, REPS_20 + 1))
    for rep in range(1, REPS_20 + 1):
        assert set(order[rep]) == {key[1] for key in by if key[0] == rep}
        assert set(order[rep].values()) == set(range(1, 8))
    return {"rows": rows, "order": order, "by": by, "host": members["host.txt"]}


def load_p609_warm():
    path = P609_RESULTS / "raw-realloc_x2_warm.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    by = {(row["rep"], row["arm"]): row for row in rows}
    assert len(rows) == 320 and len(by) == 320
    return {"rows": rows, "by": by, "arms_present": tuple(sorted(set(r["arm"] for r in rows)))}


def normalize_cpu(text):
    cleaned = text.strip()
    cleaned = re.sub(r"\s*\(\d+\s+logical cores\)\s*$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    assert cleaned, "empty CPU model after normalization"
    return cleaned


def p601_order_for(rep):
    shift = ((rep - 1) // 2) % len(P617_ARMS)
    shifted = P617_ARMS[shift:] + P617_ARMS[:shift]
    return tuple(reversed(shifted)) if rep % 2 == 0 else shifted


def anchor_counts(order, reps, ctl="sefer_control", base="sefer"):
    after = before = imm_after = imm_before = nonadj = 0
    for rep in range(1, reps + 1):
        pc, pb = _position(order, rep, ctl), _position(order, rep, base)
        if pc > pb:
            after += 1
        elif pc < pb:
            before += 1
        else:
            raise ValueError("anchor arms share a position at rep %d" % rep)
        if pc == pb + 1:
            imm_after += 1
        elif pb == pc + 1:
            imm_before += 1
        else:
            nonadj += 1
    return (after, before, imm_after, imm_before, nonadj)


def position_counts(order, arms, reps):
    return {
        (arm, pos): sum(1 for rep in range(1, reps + 1) if _position(order, rep, arm) == pos)
        for arm in arms
        for pos in range(1, len(arms) + 1)
    }

# ------------------------------------------------------------------ audit
def build_audit():
    lines = []
    p617 = {(run, job): load_p617(run, job) for run in P617_RUNS for job in P617_JOBS}

    # A. P617 rotation balance across all 6 archives.
    rot_anchors, rot_positions = [], []
    for key in [(r, j) for r in P617_RUNS for j in P617_JOBS]:
        data = p617[key]
        rot_anchors.append(anchor_counts(data["order"], REPS_80))
        rot_positions.append(tuple(sorted(position_counts(data["order"], P617_ARMS, REPS_80).items())))
    assert len(set(rot_anchors)) == 1 and len(set(rot_positions)) == 1
    rot_anchor, rot_pos = rot_anchors[0], dict(rot_positions[0])
    assert set(rot_pos.values()) == {16}
    lines.append("P617 rotation balance (order.txt, %d/%d archives, %d/80 reps each):"
                 % (len(p617), len(p617), REPS_80))
    lines.append("  anchor relative order: control after sefer %d/80, control before sefer %d/80"
                 % (rot_anchor[0], rot_anchor[1]))
    lines.append("  anchor adjacency: control immediately after sefer %d/80, "
                 "sefer immediately after control %d/80, non-adjacent %d/80"
                 % (rot_anchor[2], rot_anchor[3], rot_anchor[4]))
    per_pos = next(iter(rot_pos.values()))
    lines.append("  block positions: every arm at every position %d/80 "
                 "(5 arms x 5 positions x %d = %d/400)"
                 % (per_pos, per_pos, sum(rot_pos.values())))

    # A. ABBA candidate order from p601.order_for.
    abba_order = {rep: {arm: pos for pos, arm in enumerate(p601_order_for(rep), 1)}
                  for rep in range(1, REPS_80 + 1)}
    abba_anchor = anchor_counts(abba_order, REPS_80)
    abba_pos = position_counts(abba_order, P617_ARMS, REPS_80)
    assert set(abba_pos.values()) == {16}
    abba_pairs = []
    for i in range(len(P617_ARMS)):
        for j in range(i + 1, len(P617_ARMS)):
            a, b = P617_ARMS[i], P617_ARMS[j]
            n_ab = sum(1 for rep in range(1, REPS_80 + 1)
                       if _position(abba_order, rep, a) > _position(abba_order, rep, b))
            abba_pairs.append((a, b, n_ab, REPS_80 - n_ab))
    assert all(x[2] == 40 and x[3] == 40 for x in abba_pairs)
    lines.append("ABBA balance check (p601 order_for, 5 arms, 80/80 reps):")
    lines.append("  anchor relative order: control after sefer %d/80, control before sefer %d/80"
                 % (abba_anchor[0], abba_anchor[1]))
    lines.append("  anchor adjacency: control immediately after sefer %d/80, "
                 "sefer immediately after control %d/80, non-adjacent %d/80"
                 % (abba_anchor[2], abba_anchor[3], abba_anchor[4]))
    lines.append("  block positions: every arm at every position %d/80; "
                 "every unordered pair %d/80 each order"
                 % (next(iter(abba_pos.values())), abba_pairs[0][2]))

    # B. P617 Job W anchor.
    lines.append("P617 Job W anchor (sefer_control/sefer, 3 valid runs):")
    job_w_anchor = {}
    for run in P617_RUNS:
        data = p617[(run, "warm")]
        p = pair_split(data["by"], data["order"], "sefer_control", "sefer", reps=REPS_80)
        assert p["n_later"] == 64 and p["n_earlier"] == 16 and p["n_all"] == 80
        job_w_anchor[run] = p
        lines.append("  %s: after(%d/80) %.4f [%.4f;%.4f], before(%d/80) %.4f [%.4f;%.4f], "
                     "all(%d/80) %.4f [%.4f;%.4f], balanced %.4f"
                     % (run, p["n_later"], p["gm_later"], p["ci_later"][1], p["ci_later"][2],
                        p["n_earlier"], p["gm_earlier"], p["ci_earlier"][1], p["ci_earlier"][2],
                        p["n_all"], p["gm_all"], p["ci_all"][1], p["ci_all"][2], p["balanced"]))

    # C. P617 Job R anchor split.
    lines.append("P617 Job R anchor (sefer_control/sefer, 3 valid runs):")
    job_r_anchor = {}
    for run in P617_RUNS:
        data = p617[(run, "repeat")]
        p = pair_split(data["by"], data["order"], "sefer_control", "sefer", reps=REPS_80)
        assert p["n_later"] == 64 and p["n_earlier"] == 16 and p["n_all"] == 80
        job_r_anchor[run] = p
        lines.append("  %s: after(%d/80) %.4f, before(%d/80) %.4f, all(%d/80) %.4f"
                     % (run, p["n_later"], p["gm_later"], p["n_earlier"], p["gm_earlier"],
                        p["n_all"], p["gm_all"]))

    # D. P617 Job W sefer_hpbmin1/sefer_rmmin1 split.
    lines.append("P617 Job W sefer_hpbmin1/sefer_rmmin1 order split:")
    for run in P617_RUNS:
        data = p617[(run, "warm")]
        p = pair_split(data["by"], data["order"], "sefer_hpbmin1", "sefer_rmmin1", reps=REPS_80)
        assert p["n_later"] == 64 and p["n_earlier"] == 16
        lines.append("  %s: later(%d/80) %.4f, earlier(%d/80) %.4f"
                     % (run, p["n_later"], p["gm_later"], p["n_earlier"], p["gm_earlier"]))

    # E. P617 Job W order-balanced key ratios.
    lines.append("P617 Job W order-balanced key ratios (run2 | rep1 | rep2):")
    w_bal = {}
    for run in P617_RUNS:
        data = p617[(run, "warm")]
        for num, den in P617_KEY_PAIRS:
            w_bal[(run, num, den)] = pair_split(
                data["by"], data["order"], num, den, reps=REPS_80)["balanced"]
    for num, den in P617_KEY_PAIRS:
        vals = [w_bal[(run, num, den)] for run in P617_RUNS]
        lines.append("  %s/%s %.4f | %.4f | %.4f" % (num, den, vals[0], vals[1], vals[2]))

    # F. P617 Job R adequacy at frozen R=512.
    lines.append("P617 Job R adequacy at R=512 (per-arm median wall ms, 80/80 records per arm):")
    r_min_by_run, adequacy = {}, {}
    for run in P617_RUNS:
        data = p617[(run, "repeat")]
        med_ns = {}
        for arm in P617_ARMS:
            vals = [float(_lookup(data["by"], rep, arm)["wall_ns"])
                    for rep in range(1, REPS_80 + 1)]
            assert len(vals) == 80
            med_ns[arm] = statistics.median(vals)
        min_ns = min(med_ns.values())
        min_ms = min_ns / 1000000.0
        r_min = math.ceil(R_BASE_REPEAT * 100000000.0 / min_ns)
        proj_ms = min_ns * (R_CHOSEN / float(R_BASE_REPEAT)) / 1000000.0
        r_min_by_run[run] = r_min
        adequacy[run] = {"med_ns": med_ns, "min_ns": min_ns, "min_ms": min_ms,
                         "r_min": r_min, "proj_ms": proj_ms}
        arm_text = " ".join("%s=%.1f" % (arm, med_ns[arm] / 1000000.0) for arm in P617_ARMS)
        lines.append("  %s: %s | min=%.2f ms | R_min=%d | min@R1024=%.1f ms"
                     % (run, arm_text, min_ms, r_min, proj_ms))
    overall_r_min = max(r_min_by_run.values())
    overall_min_ns = min(adequacy[run]["min_ns"] for run in P617_RUNS)
    assert R_CHOSEN >= overall_r_min
    assert R_CHOSEN > 0 and (R_CHOSEN & (R_CHOSEN - 1)) == 0
    lines.append("  overall: R_min=%d, chosen R=%d (power of two; R_min from unrounded median minimum %.2f ms)"
                 % (overall_r_min, R_CHOSEN, overall_min_ns / 1000000.0))

    # H. P615 ABBA anchor split (12 archives).
    p615 = {(run, sc): load_p615(run, sc) for run in P615_RUNS for sc in P615_SCENARIOS}
    p615_jobs = []
    for run in P615_RUNS:
        for scenario in P615_SCENARIOS:
            data = p615[(run, scenario)]
            assert len(data["rows"]) == 140
            p = pair_split(data["by"], data["order"], "sefer_control", "sefer", reps=REPS_20)
            assert p["n_later"] == 10 and p["n_earlier"] == 10 and p["n_all"] == 20
            lo, hi = p["ci_all"][1], p["ci_all"][2]
            p615_jobs.append({
                "label": "%s %s" % (run, scenario),
                "n_later": p["n_later"], "n_earlier": p["n_earlier"],
                "after_gm": p["gm_later"], "before_gm": p["gm_earlier"],
                "shift": math.log(p["gm_later"]) - math.log(p["gm_earlier"]),
                "lo": lo, "hi": hi, "pass": lo >= 0.98 and hi <= 1.02,
            })
    assert len(p615_jobs) == 12
    after_min = min(j["after_gm"] for j in p615_jobs)
    after_max = max(j["after_gm"] for j in p615_jobs)
    before_min = min(j["before_gm"] for j in p615_jobs)
    before_max = max(j["before_gm"] for j in p615_jobs)
    mean_shift = sum(j["shift"] for j in p615_jobs) / len(p615_jobs)
    after_gt_before = sum(1 for j in p615_jobs if j["after_gm"] > j["before_gm"])
    pass_count = sum(1 for j in p615_jobs if j["pass"])
    failing = [j for j in p615_jobs if not j["pass"]]
    failing_labels = [j["label"] for j in failing]
    failing_text = ", ".join("%s [%.6f,%.6f]" % (j["label"], j["lo"], j["hi"]) for j in failing)
    lines.append("P615 ABBA anchor split (%d/%d jobs, 10/20 each order):"
                 % (len(p615_jobs), len(p615_jobs)))
    lines.append("  after gm range %.4f..%.4f; before gm range %.4f..%.4f; "
                 "mean log shift %+.4f; after>before %d/%d jobs"
                 % (after_min, after_max, before_min, before_max, mean_shift,
                    after_gt_before, len(p615_jobs)))
    lines.append("  control anchor PASS %d/%d jobs; failing %d/%d: %s"
                 % (pass_count, len(p615_jobs), len(failing), len(p615_jobs), failing_text))

    # G. P609 warm rotation facts.
    p609 = load_p609_warm()
    p609_arms_present = p609["arms_present"]
    assert "sefer_control" not in p609_arms_present
    assert set(p609_arms_present) == set(P609_ARMS)
    p609_by = p609["by"]
    for arm in P609_ARMS:
        assert sum(1 for row in p609["rows"] if row["arm"] == arm) == 80
    p609_order = {rep: {P609_ARMS[(rep + k) % 4]: k + 1 for k in range(4)}
                  for rep in range(1, REPS_80 + 1)}
    for rep in range(1, REPS_80 + 1):
        assert set(p609_order[rep]) == set(P609_ARMS)
        assert set(p609_order[rep].values()) == {1, 2, 3, 4}
    assert set(position_counts(p609_order, P609_ARMS, REPS_80).values()) == {20}
    arm_gm = {arm: gm([_lookup(p609_by, rep, arm)["ns_per_op"] for rep in range(1, REPS_80 + 1)])
              for arm in P609_ARMS}
    pos_norm = {}
    for pos in range(1, 5):
        vals = []
        for rep in range(1, REPS_80 + 1):
            for arm in P609_ARMS:
                if _position(p609_order, rep, arm) == pos:
                    vals.append(_lookup(p609_by, rep, arm)["ns_per_op"] / arm_gm[arm])
        assert len(vals) == 80
        pos_norm[pos] = gm(vals)
    p609_splits = {(num, den): pair_split(p609_by, p609_order, num, den, reps=REPS_80)
                   for num, den in P609_PAIRS}
    p609_med_ms = {}
    for arm in P609_ARMS:
        vals = [float(_lookup(p609_by, rep, arm)["wall_ns"]) for rep in range(1, REPS_80 + 1)]
        assert len(vals) == 80
        p609_med_ms[arm] = statistics.median(vals) / 1000000.0
    lines.append("P609 warm rotation facts (4 arms, no sefer_control):")
    lines.append("  position-normalized GM (80/80 per position): "
                 + " ".join("p%d %.5f" % (pos, pos_norm[pos]) for pos in range(1, 5)))
    lines.append("  relative-order counts (later/earlier): "
                 + ", ".join("%s/%s %d/%d" % (num, den, p609_splits[(num, den)]["n_later"],
                                              p609_splits[(num, den)]["n_earlier"])
                             for num, den in P609_PAIRS))
    lines.append("  order-balanced: "
                 + ", ".join("%s/%s %.4f" % (num, den, p609_splits[(num, den)]["balanced"])
                             for num, den in P609_PAIRS))
    median_parts = []
    for arm in P609_ARMS:
        m = p609_med_ms[arm]
        if arm == "sefer":
            median_parts.append("%s=%.4f (x512 %.1f, x1024 %.1f)" % (arm, m, m * 512.0, m * 1024.0))
        else:
            median_parts.append("%s=%.4f (%.1f, %.1f)" % (arm, m, m * 512.0, m * 1024.0))
    lines.append("  P609 warm medians (ms, 80/80 per arm): " + ", ".join(median_parts))

    # I. CPU class table over the 21 archived jobs.
    cpu_counts = {}

    def bump_cpu(model_text):
        model = normalize_cpu(model_text)
        cpu_counts[model] = cpu_counts.get(model, 0) + 1

    p609_machine_files = sorted(P609_RESULTS.glob("machine-*.txt"))
    assert len(p609_machine_files) == 3
    for path in p609_machine_files:
        match = re.search(r"^cpu:\s*(.+?)\s*$", path.read_text(encoding="utf-8"), re.M)
        assert match is not None, "missing cpu line in %s" % path.name
        bump_cpu(match.group(1))
    p615_cpu_count = 0
    for run in P615_RUNS:
        for scenario in P615_SCENARIOS:
            match = re.search(r"(?:^|;\s*)cpu=([^;]+)", p615[(run, scenario)]["host"], re.M)
            assert match is not None, "missing cpu field in P615 host.txt"
            bump_cpu(match.group(1))
            p615_cpu_count += 1
    p617_cpu_count = 0
    for run in P617_RUNS:
        for job in P617_JOBS:
            match = re.search(r"^cpu:\s*(.+?)\s*$", p617[(run, job)]["machine"], re.M)
            assert match is not None, "missing cpu line in P617 machine.txt"
            bump_cpu(match.group(1))
            p617_cpu_count += 1
    p609_cpu_count = len(p609_machine_files)
    cpu_total = sum(cpu_counts.values())
    assert p609_cpu_count == 3 and p615_cpu_count == 12 and p617_cpu_count == 6
    assert len(cpu_counts) == 6
    assert cpu_total == 21
    assert cpu_counts == EXPECTED_CPU_COUNTS
    cpu_casefold_classes = {name.casefold() for name in cpu_counts}
    assert len(cpu_casefold_classes) == len(cpu_counts)
    cpu_casefold_collisions = len(cpu_counts) - len(cpu_casefold_classes)
    assert cpu_casefold_collisions == 0
    ranked_cpu = sorted(cpu_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    assert len(ranked_cpu) == 6
    top3, others = ranked_cpu[:3], ranked_cpu[3:]
    lines.append("CPU class table (%d/%d archived jobs: P609 %d + P615 %d + P617 %d):"
                 % (cpu_total, cpu_total, p609_cpu_count, p615_cpu_count, p617_cpu_count))
    for name, count in top3:
        lines.append("  %s %d/%d (%.1f%%)" % (name, count, cpu_total, count * 100.0 / cpu_total))
    others_total = sum(count for _, count in others)
    lines.append("  others %d/%d (%.1f%%): %s"
                 % (others_total, cpu_total, others_total * 100.0 / cpu_total,
                    ", ".join("%s %d/%d" % (name, count, cpu_total) for name, count in others)))
    count_9v74 = cpu_counts["AMD EPYC 9V74 80-Core Processor"]
    count_8573c = cpu_counts["INTEL(R) XEON(R) PLATINUM 8573C"]
    assert count_9v74 == 3 and count_8573c == 7
    lines.append("  normalization: trim, strip trailing ' (<N> logical cores)', collapse whitespace, "
                 "case-sensitive; %d/%d parsed, %d/%d classes, case-fold collisions %d/%d"
                 % (cpu_total, cpu_total, len(cpu_counts), len(cpu_counts),
                    cpu_casefold_collisions, len(cpu_counts)))

    # J. P617 storage facts from manifest.sha256.json.
    manifest = json.loads((P617_RESULTS / "manifest.sha256.json").read_text(encoding="utf-8"))
    archives, members = manifest["archives"], manifest["members"]
    expected_archive_names = set("p617-%s-%s.tar.gz" % (run, job)
                                 for run in P617_RUNS for job in P617_JOBS)
    assert set(archives) == expected_archive_names
    compressed = [int(entry["bytes"]) for entry in archives.values()]
    uncompressed = [int(entry["uncompressed_bytes"]) for entry in archives.values()]
    min_comp, max_comp = min(compressed), max(compressed)
    min_unc, max_unc = min(uncompressed), max(uncompressed)
    raw_members = {name: int(entry["bytes"]) for name, entry in members.items()
                   if name.rsplit("/", 1)[-1] == "raw.jsonl"}
    assert len(raw_members) == 6
    min_raw, max_raw = min(raw_members.values()), max(raw_members.values())
    max_member_name, max_member_entry = max(members.items(), key=lambda kv: int(kv[1]["bytes"]))
    max_member_bytes = int(max_member_entry["bytes"])
    assert max_member_name.rsplit("/", 1)[-1] == "raw.jsonl"
    assert max_member_bytes < 2 * 1024 * 1024
    lines.append("P617 storage facts (manifest.sha256.json):")
    lines.append("  max single member %d B (raw.jsonl; raw.jsonl range %d..%d B = "
                 "%.1f..%.1f KiB; %.4f MiB) < 2 MiB"
                 % (max_member_bytes, min_raw, max_raw, min_raw / 1024.0, max_raw / 1024.0,
                    max_member_bytes / (1024.0 * 1024.0)))
    lines.append("  per-archive uncompressed %d..%d B (%.1f..%.1f KiB); "
                 "compressed archives %d..%d B"
                 % (min_unc, max_unc, min_unc / 1024.0, max_unc / 1024.0, min_comp, max_comp))

    return {
        "lines": lines, "p617_rot_anchor": rot_anchor, "p617_rot_pos": rot_pos,
        "abba_anchor": abba_anchor, "abba_pos": abba_pos, "abba_pairs": abba_pairs,
        "job_w_anchor": job_w_anchor, "job_r_anchor": job_r_anchor,
        "r_min_by_run": r_min_by_run, "overall_r_min": overall_r_min, "chosen_r": R_CHOSEN,
        "adequacy": adequacy, "p615_jobs": p615_jobs, "p615_fail_labels": failing_labels,
        "p609_arms": p609_arms_present, "p609_pos_norm": pos_norm,
        "p609_splits": p609_splits, "p609_med_ms": p609_med_ms,
        "cpu_total": cpu_total, "cpu_counts": dict(cpu_counts),
        "storage": {"max_member_bytes": max_member_bytes, "min_raw": min_raw,
                    "max_raw": max_raw, "min_unc": min_unc, "max_unc": max_unc,
                    "min_comp": min_comp, "max_comp": max_comp},
    }


EXPECTED_LINES = [
    "P617 rotation balance (order.txt, 6/6 archives, 80/80 reps each):",
    "  anchor relative order: control after sefer 64/80, control before sefer 16/80",
    "  anchor adjacency: control immediately after sefer 64/80, sefer immediately after control 0/80, non-adjacent 16/80",
    "  block positions: every arm at every position 16/80 (5 arms x 5 positions x 16 = 400/400)",
    "ABBA balance check (p601 order_for, 5 arms, 80/80 reps):",
    "  anchor relative order: control after sefer 40/80, control before sefer 40/80",
    "  anchor adjacency: control immediately after sefer 32/80, sefer immediately after control 32/80, non-adjacent 16/80",
    "  block positions: every arm at every position 16/80; every unordered pair 40/80 each order",
    "P617 Job W anchor (sefer_control/sefer, 3 valid runs):",
    "  run2: after(64/80) 0.9370 [0.9164;0.9580], before(16/80) 1.0393 [0.9630;1.1215], all(80/80) 0.9566 [0.9336;0.9801], balanced 0.9868",
    "  rep1: after(64/80) 0.9385 [0.9177;0.9597], before(16/80) 1.0104 [0.9489;1.0759], all(80/80) 0.9524 [0.9316;0.9738], balanced 0.9738",
    "  rep2: after(64/80) 0.9616 [0.9383;0.9854], before(16/80) 1.0343 [0.9627;1.1112], all(80/80) 0.9757 [0.9522;0.9998], balanced 0.9973",
    "P617 Job R anchor (sefer_control/sefer, 3 valid runs):",
    "  run2: after(64/80) 0.9977, before(16/80) 0.9994, all(80/80) 0.9981",
    "  rep1: after(64/80) 0.9992, before(16/80) 0.9983, all(80/80) 0.9990",
    "  rep2: after(64/80) 0.9991, before(16/80) 0.9957, all(80/80) 0.9984",
    "P617 Job W sefer_hpbmin1/sefer_rmmin1 order split:",
    "  run2: later(64/80) 0.9144, earlier(16/80) 0.9954",
    "  rep1: later(64/80) 0.9142, earlier(16/80) 0.9834",
    "  rep2: later(64/80) 0.9118, earlier(16/80) 1.0117",
    "P617 Job W order-balanced key ratios (run2 | rep1 | rep2):",
    "  sefer_control/sefer 0.9868 | 0.9738 | 0.9973",
    "  sefer_hpbmin1/sefer 0.4415 | 0.4352 | 0.4364",
    "  sefer/mi 2.2389 | 2.2180 | 2.2254",
    "  sefer_hpbmin1/mi 1.0089 | 1.0025 | 0.9837",
    "P617 Job R adequacy at R=512 (per-arm median wall ms, 80/80 records per arm):",
    "  run2: sefer=483.6 sefer_control=482.6 sefer_rmmin1=86.0 sefer_hpbmin1=84.3 mi=58.9 | min=58.89 ms | R_min=870 | min@R1024=117.8 ms",
    "  rep1: sefer=383.4 sefer_control=382.7 sefer_rmmin1=130.0 sefer_hpbmin1=129.4 mi=136.1 | min=129.42 ms | R_min=396 | min@R1024=258.8 ms",
    "  rep2: sefer=532.9 sefer_control=533.2 sefer_rmmin1=83.5 sefer_hpbmin1=83.7 mi=55.6 | min=55.56 ms | R_min=922 | min@R1024=111.1 ms",
    "  overall: R_min=922, chosen R=1024 (power of two; R_min from unrounded median minimum 55.56 ms)",
    "P615 ABBA anchor split (12/12 jobs, 10/20 each order):",
    "  after gm range 0.9833..1.0156; before gm range 0.9486..1.0291; mean log shift +0.0028; after>before 6/12 jobs",
    "  control anchor PASS 7/12 jobs; failing 5/12: run1 wild [0.974700,1.012154], run2 wild [0.936058,1.029279], run2 phase [0.987061,1.041105], run3 large [0.978279,0.999181], run3 wild [0.975428,1.014540]",
    "P609 warm rotation facts (4 arms, no sefer_control):",
    "  position-normalized GM (80/80 per position): p1 0.99562 p2 0.99408 p3 0.99777 p4 1.01264",
    "  relative-order counts (later/earlier): sefer_rmmin1/sefer 60/20, sefer_hpbmin1/sefer 40/40, sefer/mi 60/20, sefer_hpbmin1/mi 20/60",
    "  order-balanced: sefer_rmmin1/sefer 0.5244, sefer_hpbmin1/sefer 0.5121, sefer/mi 2.7832, sefer_hpbmin1/mi 1.4685",
    "  P609 warm medians (ms, 80/80 per arm): sefer=1.2128 (x512 621.0, x1024 1241.9), sefer_rmmin1=0.6347 (325.0, 649.9), sefer_hpbmin1=0.6235 (319.2, 638.4), mi=0.4181 (214.1, 428.1)",
    "CPU class table (21/21 archived jobs: P609 3 + P615 12 + P617 6):",
    "  INTEL(R) XEON(R) PLATINUM 8573C 7/21 (33.3%)",
    "  AMD EPYC 7763 64-Core Processor 6/21 (28.6%)",
    "  AMD EPYC 9V74 80-Core Processor 3/21 (14.3%)",
    "  others 5/21 (23.8%): Intel(R) Xeon(R) 6973P-C 2/21, Intel(R) Xeon(R) 6975P-C 2/21, AMD EPYC 9V45 96-Core Processor 1/21",
    "  normalization: trim, strip trailing ' (<N> logical cores)', collapse whitespace, case-sensitive; 21/21 parsed, 6/6 classes, case-fold collisions 0/6",
    "P617 storage facts (manifest.sha256.json):",
    "  max single member 946151 B (raw.jsonl; raw.jsonl range 934516..946151 B = 912.6..924.0 KiB; 0.9023 MiB) < 2 MiB",
    "  per-archive uncompressed 973348..985180 B (950.5..962.1 KiB); compressed archives 28374..30733 B",
]


def run_assertions(ctx):
    assert "%.5f" % tcrit_975(79) == "1.99045"
    assert "%.6f" % tcrit_975(19) == "2.093024"
    assert abs(tcrit_975(79) - 1.99045) < 5e-6
    assert abs(tcrit_975(19) - 2.093024) < 5e-7
    lines = ctx["lines"]
    assert len(lines) == len(EXPECTED_LINES) == 47
    for idx, (got, want) in enumerate(zip(lines, EXPECTED_LINES), 1):
        assert got == want, "canonical line %d mismatch:\n got: %r\nwant: %r" % (idx, got, want)
    assert ctx["p617_rot_anchor"] == (64, 16, 64, 0, 16)
    assert set(ctx["p617_rot_pos"].values()) == {16}
    assert sum(ctx["p617_rot_pos"].values()) == 400
    assert ctx["abba_anchor"] == (40, 40, 32, 32, 16)
    assert set(ctx["abba_pos"].values()) == {16}
    assert len(ctx["abba_pairs"]) == 10
    assert all(n_ab == 40 and n_ba == 40 for _, _, n_ab, n_ba in ctx["abba_pairs"])
    assert ctx["overall_r_min"] == 922
    assert ctx["chosen_r"] == 1024
    assert ctx["chosen_r"] >= ctx["overall_r_min"]
    assert (ctx["chosen_r"] & (ctx["chosen_r"] - 1)) == 0
    assert ctx["r_min_by_run"] == {"run2": 870, "rep1": 396, "rep2": 922}
    assert ctx["p609_arms"] == ("mi", "sefer", "sefer_hpbmin1", "sefer_rmmin1")
    assert "sefer_control" not in ctx["p609_arms"]
    assert len(ctx["p615_jobs"]) == 12
    assert all(job["n_later"] == 10 and job["n_earlier"] == 10 for job in ctx["p615_jobs"])
    assert ctx["p615_fail_labels"] == [
        "run1 wild", "run2 wild", "run2 phase", "run3 large", "run3 wild"]
    assert sum(1 for job in ctx["p615_jobs"] if job["pass"]) == 7
    assert sum(1 for job in ctx["p615_jobs"] if job["after_gm"] > job["before_gm"]) == 6
    assert ctx["cpu_total"] == 21
    assert ctx["cpu_counts"] == EXPECTED_CPU_COUNTS
    storage = ctx["storage"]
    assert storage["max_member_bytes"] == 946151
    assert storage["max_member_bytes"] < 2 * 1024 * 1024
    assert storage["min_raw"] == 934516 and storage["max_raw"] == 946151
    assert storage["min_unc"] == 973348 and storage["max_unc"] == 985180
    assert storage["min_comp"] == 28374 and storage["max_comp"] == 30733


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="P624 order audit recomputed from committed P609/P615/P617 archives.")
    parser.add_argument("--check", action="store_true",
                        help="assert every frozen number and print the canonical audit lines")
    parser.add_argument("--selftest", action="store_true",
                        help="same assertions as --check with a selftest OK line")
    args = parser.parse_args(argv)
    ctx = build_audit()
    run_assertions(ctx)
    for line in ctx["lines"]:
        print(line)
    print("P624 order audit check: PASS")
    if args.selftest:
        print("selftest OK: %d canonical lines and frozen figures verified from committed archives"
              % len(ctx["lines"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
