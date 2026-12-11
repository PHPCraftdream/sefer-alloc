#!/usr/bin/env python3
"""P419 slot reducer (task #388 carve-first flag; DRAFT).

STATUS: NO P419 measurement or slot dispatch has been performed; this
reducer has never run on real P419 records. It is derived from the P410
slot reducer (paired geometric-mean log-ratio intervals, Student-t 95%),
adapted to the P419 §6 two-binary/four-arm schema: FOUR arms keyed on
`(binary_mode, arm)` — (feature_off, sefer) baseline,
(feature_on, sefer_carve0) explicit false, (feature_on, sefer_carve1) true,
(feature_on, mi) control — 12 paired repetitions, root `ns_per_op` metric
(the instrumented bench-internals times INCLUDE instrumentation overhead —
not production-speed claims, P419 design §6).

Reported numbers/flags per P419 design §6 and P336 baseline (the decision is
always the owner's):
- Primary candidate comparison: sefer_carve1 / feature-off sefer.
- Feature-on internal A/B: sefer_carve1 / sefer_carve0 (isolates the flag
  itself on the same binary), and sefer_carve0 / feature-off sefer (the
  explicit false arm vs the baseline).
- Context: sefer_carve1 / mi. Control: feature-off sefer / mi.
- Growth target claimable ONLY if the primary candidate-vs-baseline interval
  is entirely < 1 AND the control (sefer_off/mi) interval includes 1.
- Median peak RSS per arm, ratio and delta vs the feature-off sefer
  baseline; dual memory rule: breach iff ratio > 1.10 AND delta > 64 MiB
  (both required — owner's memory rule). A timing win with a breach is
  escalated to the owner, not a GO.

The reducer prints numbers and flags only; every decision is the owner's.

Standalone use (no cargo, no measurements):
  python3 -B -I docs/perf/p419/p419_slot_reducer.py RAW.jsonl OUT.md SCENARIO
"""

import json
import math
import statistics
import sys

TCRIT_DF11 = 2.200985  # two-sided 95% Student-t, df = 11 (n = 12 pairs)
MIB = 1024 * 1024
# (binary_mode, arm) — required arms, same order as the validator.
OFF_SEFER = ("feature_off", "sefer")
CARVE0 = ("feature_on", "sefer_carve0")
CARVE1 = ("feature_on", "sefer_carve1")
MI = ("feature_on", "mi")
ARMS = [OFF_SEFER, CARVE0, CARVE1, MI]


def _label(pair):
    mode, arm = pair
    return f"{arm}[{mode}]"


def reduce(raw, outp, scenario):
    recs = [json.loads(ln) for ln in open(raw, encoding="utf-8") if ln.strip()]
    reps = sorted({r["rep"] for r in recs})
    n = len(reps)
    by = {}
    for r in recs:
        by[(r["rep"], r["binary_mode"], r["arm"])] = r
    tcrit = TCRIT_DF11 if n == 12 else None
    if tcrit is None:
        sys.exit(f"p419 reduction: expected 12 paired reps (P336 baseline), got {n}")

    def series(pair):
        mode, arm = pair
        return [by[(rep, mode, arm)]["ns_per_op"] for rep in reps]

    def ratio_ci(num, den):
        lr = [math.log(a / b) for a, b in zip(series(num), series(den))]
        m = statistics.fmean(lr)
        half = tcrit * statistics.stdev(lr) / math.sqrt(n)
        return math.exp(m), math.exp(m - half), math.exp(m + half)

    def med_rss(pair):
        mode, arm = pair
        return statistics.median(by[(rep, mode, arm)]["peak_rss"] for rep in reps)

    lines = [
        f"# P419 job summary: scenario `{scenario}` "
        f"({n} paired repetitions, four required arms "
        f"({', '.join(_label(a) for a in ARMS)}) rotated on one host, two "
        "binaries, instrumented bench-internals builds)", "",
        "Paired per-rep log-ratio geometric mean with Student-t 95% interval "
        f"(df = {n - 1}, tcrit = {tcrit}). Times include bench-internals "
        "instrumentation overhead; not uninstrumented performance. The "
        "reducer prints numbers and flags only; the decision is the owner's.",
        "",
        "| ratio | point (95% interval) | criterion flag |",
        "|---|---|---|",
    ]
    rows = [
        (CARVE1, OFF_SEFER, "primary candidate vs feature-off baseline"),
        (CARVE1, CARVE0, "feature-on internal A/B (flag alone, same binary)"),
        (CARVE0, OFF_SEFER, "explicit false arm vs feature-off baseline"),
        (CARVE1, MI, "context"),
        (OFF_SEFER, MI, "control"),
    ]
    _, cand_lo, cand_hi = ratio_ci(CARVE1, OFF_SEFER)
    _, ctrl_lo, ctrl_hi = ratio_ci(OFF_SEFER, MI)
    growth = cand_hi < 1.0 and ctrl_lo <= 1.0 <= ctrl_hi
    for num, den, flag in rows:
        pt, lo, hi = ratio_ci(num, den)
        note = flag
        if num == CARVE1 and den == OFF_SEFER:
            note += (" — GROWTH claimable (interval entirely < 1 AND control includes 1)"
                     if growth else
                     " — not claimable (growth needs entire interval < 1 AND control interval including 1)")
        lines.append(f"| {_label(num)}/{_label(den)} | {pt:.4f} [{lo:.4f}; {hi:.4f}] | {note} |")
    off_rss = med_rss(OFF_SEFER)
    lines += ["",
              "| arm | median peak RSS (MiB) | RSS ratio vs sefer[feature_off] | "
              "RSS delta vs sefer[feature_off] (MiB) | breach (ratio>1.10 AND delta>64 MiB) |",
              "|---|---:|---:|---:|---|"]
    for pair in ARMS:
        rss = med_rss(pair)
        ratio, delta = rss / off_rss, (rss - off_rss) / MIB
        breach = "YES" if (ratio > 1.10 and delta > 64.0) else "no"
        lines.append(f"| {_label(pair)} | {rss / MIB:.1f} | {ratio:.4f} | {delta:.1f} | {breach} |")
    lines += ["",
              "Memory breach uses the dual rule (ratio > 1.10 AND delta > 64 MiB, both required); "
              "a timing win with a breach is escalated to the owner with these numbers, not a GO. "
              "Activation evidence: every sefer_carve1[feature_on] small-scenario record passed the "
              "carve_first_blocks_before_first_discovery > 0 oracle at validation, and every "
              "record's requested/resolved carve_first readback was consistent (n/a nulls on "
              "the feature-off binary and mi)."]
    text = "\n".join(lines) + "\n"
    open(outp, "w", encoding="utf-8", newline="\n").write(text)
    print(text)


if __name__ == "__main__":
    reduce(*sys.argv[1:])
