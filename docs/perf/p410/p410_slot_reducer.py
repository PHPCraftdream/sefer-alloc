#!/usr/bin/env python3
"""P410 slot reducer (task #364 draft; task #410 software implemented).

STATUS: the P410 knob and the judge `sefer_rmmin1` arm are implemented, but
NO measurement or slot dispatch has been performed; this reducer has only
ever run on synthetic fixture data, not on P410 records.

Paired geometric-mean log-ratio intervals with a two-sided 95% Student-t;
the primary metric is realloc_wall_ns / ops for the timing kind (identical
to the P405 primary metric) and the root ns_per_op for the guard kind.
Median peak RSS feeds the dual RSS rule: breach iff ratio > 1.10 AND
delta > 64 MiB (both required) vs the sefer arm, per scenario and arm.

The reducer prints numbers and flags only; every decision is the owner's.

Standalone use (no cargo, no measurements):
  python3 docs/perf/p410/p410_slot_reducer.py RAW.jsonl OUT.md SCENARIO KIND
"""

import json
import math
import statistics
import sys

TCRIT_DF39 = 2.022691  # two-sided 95% Student-t, df = 39 (n = 40 pairs)
TCRIT_DF9 = 2.262157   # df = 9 (n = 10 pairs)
MIB = 1024 * 1024

TIMING_ARMS = ["sefer", "sefer_rmmin1", "sefer_rm1", "mi"]
GUARD_ARMS = ["sefer", "sefer_rmmin1", "mi"]


def _metric(rec):
    """Primary timing metric: realloc_wall_ns / ops (real record keys)."""
    return rec["realloc_counters"]["realloc_wall_ns"] / rec["ops"]


def reduce_timing(raw, outp, scenario, kind):
    recs = [json.loads(ln) for ln in open(raw, encoding="utf-8") if ln.strip()]
    arms = TIMING_ARMS if kind == "timing" else GUARD_ARMS
    reps = sorted({r["rep"] for r in recs})
    n = len(reps)
    by = {}
    for r in recs:
        by[(r["rep"], r["arm"])] = r
    tcrit = TCRIT_DF39 if n == 40 else TCRIT_DF9

    def series(arm):
        if kind == "timing":
            return [_metric(by[(rep, arm)]) for rep in reps]
        return [by[(rep, arm)]["ns_per_op"] for rep in reps]

    def ratio_ci(num, den):
        lr = [math.log(a / b) for a, b in zip(series(num), series(den))]
        m = statistics.fmean(lr)
        half = tcrit * statistics.stdev(lr) / math.sqrt(n)
        return math.exp(m), math.exp(m - half), math.exp(m + half)

    def med_rss(arm):
        return statistics.median(by[(rep, arm)]["peak_rss"] for rep in reps)

    lines = [
        f"# P410 job summary: kind `{kind}` scenario `{scenario}` "
        f"({n} paired repetitions, one host, one binary)", "",
        "Paired per-rep log-ratio geometric mean with Student-t 95% interval "
        f"(df = {n - 1}, tcrit = {tcrit}). Times include bench-internals "
        "instrumentation overhead; not uninstrumented performance. The "
        "reducer prints numbers and flags only; the decision is the owner's.",
        "",
        "| ratio | point (95% interval) | criterion flag |",
        "|---|---|---|",
    ]
    crit = {}
    if kind == "timing":
        pairs = [("sefer_rmmin1", "sefer", "primary"),
                 ("sefer_rmmin1", "mi", "context"),
                 ("sefer_rm1", "sefer", "evidence"),
                 ("sefer", "mi", "context")]
    else:
        pairs = [("sefer_rmmin1", "sefer", "primary")]
        if scenario == "large_dense":
            pairs.append(("sefer_rmmin1", "mi", "context"))
    for num, den, role in pairs:
        pt, lo, hi = ratio_ci(num, den)
        flag = "not an owner criterion"
        if role == "primary":
            # No-regression bound: 1.00 default (design §6; a preregistered
            # 1.02 must be justified in the slot YAML header BEFORE dispatch).
            bound = 1.00
            ok = hi <= bound
            flag = f"yes (upper <= {bound})" if ok else f"no (upper > {bound})"
            crit[num] = ok
        lines.append(f"| {num}/{den} | {pt:.4f} [{lo:.4f}; {hi:.4f}] | {flag} |")

    sefer_rss = med_rss("sefer")
    lines += ["",
              "| arm | median peak RSS (MiB) | RSS ratio vs sefer | RSS delta vs sefer (MiB) | breach (ratio>1.10 AND delta>64 MiB) |",
              "|---|---:|---:|---:|---|"]
    for arm in arms:
        rss = med_rss(arm)
        ratio, delta = rss / sefer_rss, (rss - sefer_rss) / MIB
        breach = "YES" if (ratio > 1.10 and delta > 64.0) else "no"
        lines.append(f"| {arm} | {rss / MIB:.1f} | {ratio:.4f} | {delta:.1f} | {breach} |")
    lines += ["",
              "Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB); "
              "a timing win with a breach is escalated to the owner with these "
              "numbers, not a GO."]
    text = "\n".join(lines) + "\n"
    open(outp, "w", encoding="utf-8", newline="\n").write(text)
    print(text)


# guard kind shares the same body (metrics already switch on kind)
reduce_guard = reduce_timing


if __name__ == "__main__":
    reduce_timing(*sys.argv[1:])
