#!/usr/bin/env python3
"""P422 idle-release slot reducer (draft; NO measurement has been run).

Prints numbers and flags only; every decision is the owner's (P416 §8).

Idle kind (scenarios large_dense_idle1 / large_dense_idle1_nopause):
  - paired per-rep log-ratio geometric mean with two-sided 95% Student-t
    (df = 9, n = 10 pairs). Each treatment is paired against its SAME
    cache-profile control (mode is the ONLY difference): `sefer_idle1` vs
    `sefer`, `sefer_cache1g_idle1` vs `sefer_cache1g`, `sefer_cache2g_idle1`
    vs `sefer_cache2g`. Budget and mode are NEVER conflated: the cache1g /
    cache2g treatments are compared ONLY against their own Lazy profile
    control, and the `sefer` comparison is reported separately as context
    (different budget, general control). On BOTH prescribed timings: the
    dense-phase root ns_per_op (pre-pause scenario time) and
    idle_protocol.post_pause_op_ns (the single post-pause Large op). Pause
    rows are excluded from every op-time comparison (pause_requested_ms is
    its own step and never charged).
  - preregistered bounds (slot YAML header): dense-phase treatment vs its
    SAME-PROFILE control upper <= 1.10; post-pause op treatment vs its
    SAME-PROFILE control upper <= 2.00 (a
    post-release fresh-reserve/miss cost is allowed; above that is escalated,
    not a GO). NO-PAUSE rows are reported but carry no timing criterion.
  - DOUBLE memory guard applied independently (each breach iff ratio > 1.10
    AND delta > 64 MiB vs the SAME-PROFILE control medians): (a) root
    peak_rss, (b) post-pause RSS = idle_protocol.rss_bytes[1] (checkpoint 2,
    after pause / before op).
  - release-oracle summary with EXPLICIT population separation. The whole-run
    ATTEMPTED-tagged population: 'attempted usable' bytes
    (`idle_release_usable_whole_run_total` / `idle_release_usable` array) are the
    SUM over ALL tagged ATTEMPTS, INCLUDING failures/unconfirmed ones — the
    denominator is the attempted event count (`idle_tagged_events`), NOT any
    confirmed count. The SINGLE-OP WINDOW (capture indices [b2, b3)) is a
    SEPARATE population: `idle_events_single_op_window` is its ATTEMPT count and
    `idle_release_usable_single_op_window_total` the usable bytes summed over
    those attempts (also unconfirmed ones); `idle_confirmed_single_op_window` is
    the CONFIRMED subset COUNT only (no confirmed-byte figure is captured).
    Reported in separate tables, never summed or presented beside each other as
    one population. Attempted usable bytes are an attempt-coverage figure only:
    nothing is claimed to be RELEASED on that basis.

Baseline kind (unchanged large_dense on the same non-adaptive idle build):
  P381-style paired ns_per_op ratios vs sefer plus the median peak-RSS dual
  guard table. Context only; not P381 geometry (adaptive excluded).

Standalone use (no cargo, no measurements):
  python3 docs/perf/p422/p422_slot_reducer.py RAW.jsonl OUT.md SCENARIO KIND
KIND is "idle" or "baseline".
"""

import json
import math
import statistics
import sys

TCRIT_DF9 = 2.262157  # two-sided 95% Student-t, df = 9 (n = 10 pairs)
MIB = 1024 * 1024
PEAK_RATIO_BOUND = 1.10
PEAK_DELTA_MIB_BOUND = 64.0
DENSE_TIME_BOUND = 1.10
POST_PAUSE_TIME_BOUND = 2.00

IDLE_ARMS = [
    "sefer",
    "sefer_idle1",
    "sefer_cache1g",
    "sefer_cache1g_idle1",
    "sefer_cache2g",
    "sefer_cache2g_idle1",
    "mi",
]
BASELINE_ARMS = ["sefer", "sefer_cache1g", "sefer_cache2g", "mi"]
# Same-profile pairing: each treatment vs its own Lazy control (mode is the
# only difference). `sefer` is the general context control, reported
# separately (different budget — never conflated with the profile pairs).
PAIRED_CONTROL = {
    "sefer_idle1": "sefer",
    "sefer_cache1g_idle1": "sefer_cache1g",
    "sefer_cache2g_idle1": "sefer_cache2g",
}


def _die(msg):
    sys.exit(f"p422 reduction: {msg}")


def _ratio_ci(by, reps, num, den, metric):
    def val(rep, arm):
        r = by[(rep, arm)]
        for part in metric.split("/"):
            r = r[part]
        return r
    lr = [math.log(val(rep, num) / val(rep, den)) for rep in reps]
    m = statistics.fmean(lr)
    half = TCRIT_DF9 * statistics.stdev(lr) / math.sqrt(len(reps))
    return math.exp(m), math.exp(m - half), math.exp(m + half)


def _guard(treat_vals, ctrl_vals):
    """Dual rule applied independently; returns (ratio, delta_MiB, breach)."""
    t, c = statistics.median(treat_vals), statistics.median(ctrl_vals)
    ratio, delta = t / c, (t - c) / MIB
    return ratio, delta, ratio > PEAK_RATIO_BOUND and delta > PEAK_DELTA_MIB_BOUND


def reduce_idle(raw, outp, scenario):
    recs = [json.loads(ln) for ln in open(raw, encoding="utf-8") if ln.strip()]
    by = {}
    for r in recs:
        if not isinstance(r.get("idle_protocol"), dict):
            _die(f"rep={r.get('rep')} arm={r.get('arm')}: idle reduction needs idle_protocol")
        by[(r["rep"], r["arm"])] = r
    reps = sorted({r["rep"] for r in recs})
    if len(reps) != 10 or len(recs) != 10 * len(IDLE_ARMS):
        _die(f"expected 10 reps x {len(IDLE_ARMS)} arms, got reps={len(reps)} records={len(recs)}")
    nopause = scenario == "large_dense_idle1_nopause"
    treatments = [a for a in IDLE_ARMS if a.endswith("_idle1")]

    lines = [
        f"# P422 job summary: `{scenario}` (10 paired repetitions, one host, one binary)",
        "",
        "Paired per-rep log-ratio geometric mean, Student-t 95% (df = 9). Each treatment",
        "is compared against its SAME-PROFILE Lazy control (mode is the only difference: "
        "sefer_idle1 vs sefer, cache1g_idle1 vs cache1g, cache2g_idle1 vs cache2g); the",
        "sefer context comparison is reported SEPARATELY below (different budget, not",
        "the criterion). The dense-phase time is the root ns_per_op (dense phase only);",
        "the post-pause op time is idle_protocol.post_pause_op_ns; the 1500 ms pause is",
        "its own step and is never charged to either. Numbers and flags only; the",
        "decision is the owner's (P416 §8).",
        "",
        "| treatment | paired control | dense ns_per_op vs control (95%) | upper<=1.10 | post-pause op ns vs control (95%) | upper<=2.00 |",
        "|---|---|---|---|---|---|",
    ]
    for t in treatments:
        if nopause:
            lines.append(f"| {t} | {PAIRED_CONTROL[t]} | n/a (no-pause control C) | n/a | n/a | n/a |")
            continue
        c = PAIRED_CONTROL[t]
        d = _ratio_ci(by, reps, t, c, "ns_per_op")
        o = _ratio_ci(by, reps, t, c, "idle_protocol/post_pause_op_ns")
        lines.append(
            f"| {t} | {c} | {d[0]:.4f} [{d[1]:.4f}; {d[2]:.4f}] "
            f"| {'yes' if d[2] <= DENSE_TIME_BOUND else 'no'} "
            f"| {o[0]:.4f} [{o[1]:.4f}; {o[2]:.4f}] "
            f"| {'yes' if o[2] <= POST_PAUSE_TIME_BOUND else 'no'} |")

    lines += [
        "",
        "CONTEXT ONLY (sefer general control, DIFFERENT budget from the profile pairs): "
        "paired treatments vs sefer; reported for visibility, NOT a criterion and never "
        "conflated with the same-profile comparisons above.",
        "",
        "| treatment | dense ns_per_op vs sefer (95%) | post-pause op ns vs sefer (95%) |",
        "|---|---|---|",
    ]
    for t in treatments:
        if nopause:
            lines.append(f"| {t} | n/a (no-pause control C) | n/a |")
            continue
        d = _ratio_ci(by, reps, t, "sefer", "ns_per_op")
        o = _ratio_ci(by, reps, t, "sefer", "idle_protocol/post_pause_op_ns")
        lines.append(f"| {t} | {d[0]:.4f} [{d[1]:.4f}; {d[2]:.4f}] "
                     f"| {o[0]:.4f} [{o[1]:.4f}; {o[2]:.4f}] |")

    # Memory guard vs the SAME-PROFILE control medians (mode-only difference).
    lines += [
        "",
        "Independent double memory guard vs SAME-PROFILE control medians; breach iff",
        "ratio > 1.10 AND delta > 64 MiB (each condition applied separately, peak and",
        "post-pause independently). RSS is observation only, not proof of any release.",
        "",
        "| treatment | control | peak RSS ratio | peak delta (MiB) | peak breach | post-pause RSS ratio | post-pause delta (MiB) | post-pause breach |",
        "|---|---|---:|---:|---|---:|---:|---|",
    ]
    for t in treatments:
        c = PAIRED_CONTROL[t]
        ctrl_peak = [by[(r, c)]["peak_rss"] for r in reps]
        ctrl_post = [by[(r, c)]["idle_protocol"]["rss_bytes"][1] for r in reps]
        pr, pd, pb = _guard([by[(r, t)]["peak_rss"] for r in reps], ctrl_peak)
        qr, qd, qb = _guard(
            [by[(r, t)]["idle_protocol"]["rss_bytes"][1] for r in reps], ctrl_post)
        lines.append(f"| {t} | {c} | {pr:.4f} | {pd:.1f} | {'YES' if pb else 'no'} "
                     f"| {qr:.4f} | {qd:.1f} | {'YES' if qb else 'no'} |")

    lines += [
        "",
        "Release oracle. OP-WINDOW population ONLY here. Confirmed column =",
        "native-confirmed RELEASED events tagged idle-cause with capture index in",
        "[b2, b3) (the single post-pause op window), from",
        "idle_confirmed_single_op_window. The 'attempted usable' column sums",
        "idle-tagged usable bytes over ALL op-window events",
        "(idle_release_usable_single_op_window_total), INCLUDING unconfirmed/failed",
        "ones — its denominator is the attempted op-window count",
        "(idle_events_single_op_window), not the confirmed count, which is a separate,",
        "native-confirmed-only outcome. The whole-run attempted population is reported",
        "SEPARATELY in the next table and is never summed or presented beside these as",
        "one population.",
        "",
        "| treatment | confirmed idle releases (op window [b2,b3)) | "
        "attempted usable, op window = SUM_BYTES / attempted_window_events (bytes) | "
        "attempted op-window events (denominator) | post-pause cached usable (MiB) | headroom (MiB) | below headroom |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for t in treatments:
        confirmed, usable, attempts, cached, headroom = 0, 0, 0, None, None
        for r in reps:
            ro = by[(r, t)]["idle_protocol"]["release_oracle"]
            confirmed += ro["idle_confirmed_single_op_window"]
            usable += ro["idle_release_usable_single_op_window_total"]
            attempts += ro["idle_events_single_op_window"]
            c = by[(r, t)]["idle_protocol"]["cache_usable_bytes"][1]
            cached = c if cached is None else cached
            headroom = by[(r, t)]["idle_protocol"]["headroom_bytes"]
        below = "n/a" if cached is None else ("yes" if cached <= headroom else "no")
        ratio = f"{usable} / {attempts}"
        lines.append(f"| {t} | {confirmed} | {ratio} | {attempts} | "
                     f"{'n/a' if cached is None else format(cached / MIB, '.1f')} "
                     f"| {headroom / MIB:.1f} | {below} |")
    lines += [
        "",
        "WHOLE-RUN ATTEMPTED population (DIFFERENT population from the op-window "
        "confirmed table above): attempted-tagged idle events = idle_tagged_events "
        "(must equal idle_attempted_counter_delta) and usable bytes over ALL whole-run "
        "attempts (idle_release_usable_whole_run_total / idle_release_usable array). "
        "Reported for reconciliation only.",
        "",
        "| treatment | whole-run attempted idle events (denominator) | whole-run usable over attempts = SUM_BYTES / whole_run_attempted_events (bytes) |",
        "|---|---:|---:|",
    ]
    for t in treatments:
        events, usable = 0, 0
        for r in reps:
            ro = by[(r, t)]["idle_protocol"]["release_oracle"]
            events += ro["idle_tagged_events"]
            usable += ro["idle_release_usable_whole_run_total"]
        lines.append(f"| {t} | {events} | {usable} / {events} |")
    lines += [
        "",
        "Timing flag with a memory breach in the same row is escalated to the owner",
        "with these exact numbers; nothing here is a GO. The judge itself fails",
        "closed (exit 2) when the no-pause control shows any idle-policy release or",
        "a treatment lacks a confirmed release, so every surviving record passed",
        "the path-activation oracle.",
    ]
    text = "\n".join(lines) + "\n"
    open(outp, "w", encoding="utf-8", newline="\n").write(text)
    print(text)


def reduce_baseline(raw, outp, scenario):
    recs = [json.loads(ln) for ln in open(raw, encoding="utf-8") if ln.strip()]
    if any(isinstance(r.get("idle_protocol"), dict) for r in recs):
        _die("baseline reduction received idle_protocol records")
    by = {}
    for r in recs:
        by[(r["rep"], r["arm"])] = r
    reps = sorted({r["rep"] for r in recs})
    if len(reps) != 10 or len(recs) != 10 * len(BASELINE_ARMS):
        _die(f"expected 10 reps x {len(BASELINE_ARMS)} arms, got reps={len(reps)} records={len(recs)}")
    lines = [
        f"# P422 baseline job summary: `{scenario}` on the idle (non-adaptive) build",
        "",
        "Context only: NOT P381 slot geometry (large-cache-adaptive excluded); no",
        "causal or cross-build generalization claim. Paired log-ratio, df = 9.",
        "",
        "| arm | ns_per_op vs sefer (95%) | median peak RSS (MiB) | peak ratio | peak delta (MiB) | breach |",
        "|---|---|---:|---:|---:|---|",
    ]
    sefer_peak = [by[(r, "sefer")]["peak_rss"] for r in reps]
    for a in BASELINE_ARMS[1:]:
        pt, lo, hi = _ratio_ci(by, reps, a, "sefer", "ns_per_op")
        pr, pd, pb = _guard([by[(r, a)]["peak_rss"] for r in reps], sefer_peak)
        med = statistics.median(sefer_peak if a == "sefer" else [by[(r, a)]["peak_rss"] for r in reps])
        lines.append(f"| {a} | {pt:.4f} [{lo:.4f}; {hi:.4f}] | {med / MIB:.1f} "
                     f"| {pr:.4f} | {pd:.1f} | {'YES' if pb else 'no'} |")
    text = "\n".join(lines) + "\n"
    open(outp, "w", encoding="utf-8", newline="\n").write(text)
    print(text)


def main(argv):
    if len(argv) != 5:
        _die("usage: p422_slot_reducer.py RAW.jsonl OUT.md SCENARIO KIND")
    raw, outp, scenario, kind = argv[1:]
    if kind == "idle":
        reduce_idle(raw, outp, scenario)
    elif kind == "baseline":
        reduce_baseline(raw, outp, scenario)
    else:
        _die(f"unknown kind {kind!r}")


if __name__ == "__main__":
    main(sys.argv)
