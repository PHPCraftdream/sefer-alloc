#!/usr/bin/env python3
"""P381 slot-results digest: validates raw.jsonl artifacts and emits CSV + Markdown tables.

Stdlib only; compatible with `python -B -I`.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import re
import sys

SLOT_SHA = "8ef13d7c3eecd926b060a74ca099609b5cb990a4"
RUN_ID = "48385401982"
SCENARIOS = ["large", "large_dense", "wild", "phase", "vecgrow"]
LABELS = ["b", "cache512m", "cache1g", "cache2g", "mi"]
REPS = 10
TCRIT_DF9 = 2.262157  # Student t, two-sided 95%, df=9
N_REPS = 10
CAPS = {"cache512m": 512 * 1024 * 1024, "cache1g": 1024 * 1024 * 1024, "cache2g": 2 * 1024 * 1024 * 1024}
DEFAULT_SAVED_BUDGET = 268435456

REQUIRED_TOP_KEYS = [
    "scenario", "arm", "seed", "scale", "ops", "ns_per_op", "peak_rss", "end_rss",
    "kernel_ms", "user_ms", "faults", "seg_reserved", "seg_released",
    "anon_huge_peak", "thp_advised_bytes_delta", "p381_large_cache_hits_delta",
    "sefer_large_cache_used_post", "config_conflicts", "rep", "label",
]
REQUIRED_LCC_KEYS = [
    "raw_requested_budget_bytes", "raw_requested_headroom_bytes",
    "expected_decay_rate_bp", "expected_decay_interval_ms",
    "fixed_reuse_factor", "saved_budget_bytes", "effective_budget_bytes",
    "resolved_headroom_bytes", "resolved_decay_rate_bp",
    "resolved_decay_interval_ms", "resolved_reuse_factor",
    "config_conflicts_delta",
]

_errors = []
_warnings = []


def fail(msg):
    _errors.append(msg)


def warn(msg):
    _warnings.append(msg)


def load_records(path):
    """Load JSONL; support plain and gzip'd raw if extension says so."""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def parse_machine_txt(path):
    """Parse scenario, git HEAD, and CPU host from machine.txt."""
    info = {"host": None, "git_head": None, "scenario": None}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("git HEAD:"):
                info["git_head"] = line.split(":", 1)[1].strip()
            elif line.startswith("scenario:"):
                info["scenario"] = line.split(":", 1)[1].strip()
            elif line.startswith("cpu:"):
                m = re.match(r"cpu:\s+(.*)\s+\(\d+ logical cores\)", line.strip())
                info["host"] = m.group(1) if m else line.strip()[4:].strip()
    return info


def parse_bin_sha256(path, scenario):
    """bin.sha256: '<64hex>  <artifact path>' checksum line (not a git digest)."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    m = re.match(r"^([0-9a-f]{64})  (\S+)$", content)
    if not m:
        fail("%s: bin.sha256 does not match '<64hex>  <path>' format" % path)
        return None
    expected_path = "target/p381-slot-%s/bin/vj" % scenario
    if not m.group(2).endswith(expected_path):
        fail("%s: bin.sha256 path %r is not the expected artifact %r"
             % (path, m.group(2), expected_path))
    return m.group(1)


def mean(xs):
    return sum(xs) / len(xs)


def stdev_sample(xs):
    n = len(xs)
    if n < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def paired_log_ratio_stats(treat_vals, base_vals):
    """Geometric-mean ratio of paired samples via mean of per-rep log ratios."""
    if not treat_vals or len(treat_vals) != len(base_vals):
        return None
    logs = [math.log(t / b) for t, b in zip(treat_vals, base_vals) if t > 0 and b > 0]
    if len(logs) != len(treat_vals):
        return None
    n = len(logs)
    ml = mean(logs)
    sd = stdev_sample(logs)
    half = TCRIT_DF9 * sd / math.sqrt(n)
    return {
        "n": n,
        "geo_mean_ratio": math.exp(ml),
        "log_mean": ml,
        "log_stdev": sd,
        "ci_low": math.exp(ml - half),
        "ci_high": math.exp(ml + half),
    }


def validate_job(scenario, recs, machine, bin_sha):
    if machine["git_head"] != SLOT_SHA:
        fail("%s: git HEAD %s != slot SHA" % (scenario, machine["git_head"]))
    if machine["scenario"] != scenario:
        fail("%s: machine.txt scenario %r mismatch" % (scenario, machine["scenario"]))
    if len(recs) != 50:
        fail("%s: expected 50 records, got %d" % (scenario, len(recs)))
    seen = {}
    for r in recs:
        for k in REQUIRED_TOP_KEYS:
            if k not in r:
                fail("%s: record rep=%s label=%s missing key %r"
                     % (scenario, r.get("rep"), r.get("label"), k))
        if r["scenario"] != scenario:
            fail("%s: record scenario %r mismatch" % (scenario, r["scenario"]))
        seed = r.get("seed")
        if not (isinstance(seed, int) and not isinstance(seed, bool) and seed == 1):
            fail("%s: record rep=%s label=%s seed %r != integer 1"
                 % (scenario, r.get("rep"), r.get("label"), seed))
        scale = r.get("scale")
        if not (isinstance(scale, (int, float)) and not isinstance(scale, bool) and scale == 1):
            fail("%s: record rep=%s label=%s scale %r != numeric 1"
                 % (scenario, r.get("rep"), r.get("label"), scale))
        rep = r.get("rep")
        if not (isinstance(rep, int) and not isinstance(rep, bool) and 1 <= rep <= REPS):
            fail("%s: record label=%s rep %r not an integer in 1..%d"
                 % (scenario, r.get("label"), rep, REPS))
        label = r.get("label")
        if label not in LABELS:
            fail("%s: record rep=%s label %r not one of %r"
                 % (scenario, rep, label, LABELS))
        key = (rep, label)
        if key in seen:
            fail("%s: duplicate (rep,label) %r" % (scenario, key))
        seen[key] = r
    for rep in range(1, REPS + 1):
        for lab in LABELS:
            if (rep, lab) not in seen:
                fail("%s: missing record rep=%d label=%s" % (scenario, rep, lab))
    # one positive identical ops value across all 50 records
    ops_vals = set(r.get("ops") for r in recs)
    if len(ops_vals) != 1:
        fail("%s: ops not identical across records: %r" % (scenario, ops_vals))
    elif not all(isinstance(v, int) and v > 0 for v in ops_vals):
        fail("%s: ops not a single positive integer: %r" % (scenario, ops_vals))
    validate_configs(scenario, seen)
    validate_oracle(scenario, seen)
    return seen


def validate_configs(scenario, seen):
    for (rep, lab), r in sorted(seen.items()):
        arm = r.get("arm", "")
        if lab == "mi":
            if "large_cache_config" in r:
                fail("%s rep%d mi: must have no large_cache_config" % (scenario, rep))
            if arm != "mi":
                fail("%s rep%d mi: arm %r != 'mi'" % (scenario, rep, arm))
            continue
        if lab == "b":
            if arm != "sefer":
                fail("%s rep%d b: arm %r != 'sefer'" % (scenario, rep, arm))
        elif arm != "sefer_" + lab:
            fail("%s rep%d %s: arm %r unexpected" % (scenario, rep, lab, arm))
        c = r.get("large_cache_config")
        if c is None:
            fail("%s rep%d %s: missing large_cache_config" % (scenario, rep, lab))
            continue
        for k in REQUIRED_LCC_KEYS:
            if k not in c:
                fail("%s rep%d %s: large_cache_config missing key %r"
                     % (scenario, rep, lab, k))
        slots = c.get("slots")
        if not isinstance(slots, dict):
            fail("%s rep%d %s: large_cache_config.slots missing or not an object: %r"
                 % (scenario, rep, lab, slots))
        else:
            st = slots.get("total")
            if not (isinstance(st, int) and not isinstance(st, bool) and st > 0):
                fail("%s rep%d %s: slots.total %r is not a positive integer"
                     % (scenario, rep, lab, st))
            ae = slots.get("active_extension")
            if ae is not None and not (isinstance(ae, (int, float))
                                       and not isinstance(ae, bool)):
                fail("%s rep%d %s: slots.active_extension %r is neither a number nor null"
                     % (scenario, rep, lab, ae))
        cub = c.get("cached_used_bytes")
        if cub is not None and not (isinstance(cub, (int, float))
                                    and not isinstance(cub, bool)):
            fail("%s rep%d %s: cached_used_bytes %r is neither a number nor null"
                 % (scenario, rep, lab, cub))
        if c.get("config_conflicts_delta", -1) != r.get("config_conflicts"):
            fail("%s rep%d %s: config_conflicts_delta %r != top-level config_conflicts %r"
                 % (scenario, rep, lab, c.get("config_conflicts_delta"),
                    r.get("config_conflicts")))
        # equality alone is insufficient: require both to be exactly zero
        if c.get("config_conflicts_delta") != 0:
            fail("%s rep%d %s: config_conflicts_delta %r != 0"
                 % (scenario, rep, lab, c.get("config_conflicts_delta")))
        if r.get("config_conflicts") != 0:
            fail("%s rep%d %s: top-level config_conflicts %r != 0"
                 % (scenario, rep, lab, r.get("config_conflicts")))
        if c.get("fixed_reuse_factor") != 2 or c.get("resolved_reuse_factor") != 2:
            fail("%s rep%d %s: reuse factors not 2" % (scenario, rep, lab))
        if c.get("expected_decay_rate_bp") != 1000 or c.get("resolved_decay_rate_bp") != 1000:
            fail("%s rep%d %s: decay rate bp not 1000" % (scenario, rep, lab))
        if c.get("expected_decay_interval_ms") != 1000 or c.get("resolved_decay_interval_ms") != 1000:
            fail("%s rep%d %s: decay interval ms not 1000" % (scenario, rep, lab))
        if lab == "b":
            checks = [
                ("raw_requested_budget_bytes", None),
                ("raw_requested_headroom_bytes", None),
                ("saved_budget_bytes", DEFAULT_SAVED_BUDGET),
                ("effective_budget_bytes", None),
                ("resolved_headroom_bytes", DEFAULT_SAVED_BUDGET),
            ]
            for k, want in checks:
                if c.get(k) != want:
                    fail("%s rep%d b: %s = %r, expected %r"
                         % (scenario, rep, k, c.get(k), want))
        else:
            cap = CAPS[lab]
            for k in ["raw_requested_budget_bytes", "raw_requested_headroom_bytes",
                      "saved_budget_bytes", "effective_budget_bytes",
                      "resolved_headroom_bytes"]:
                if c.get(k) != cap:
                    fail("%s rep%d %s: %s = %r, expected cap %d"
                         % (scenario, rep, lab, k, c.get(k), cap))


def validate_oracle(scenario, seen):
    """Large-cache oracle for Sefer labels in 'large' and 'large_dense'."""
    if scenario not in ("large", "large_dense"):
        return
    for rep in range(1, REPS + 1):
        for lab in ("b", "cache512m", "cache1g", "cache2g"):
            r = seen[(rep, lab)]
            used = r.get("sefer_large_cache_used_post", 0)
            hits = r.get("p381_large_cache_hits_delta", 0)
            if used > 0 and hits > 0:
                continue
            fail("%s rep%d %s: large-cache oracle missing "
                 "(sefer_large_cache_used_post=%r, p381_large_cache_hits_delta=%r)"
                 % (scenario, rep, lab, used, hits))


def scenario_stats(scenario, seen, host):
    """Per-label medians, paired ratios, criteria flags for one scenario."""
    rows = []
    by_lab = {lab: [seen[(rep, lab)] for rep in range(1, REPS + 1)] for lab in LABELS}
    timing_fields = {"ns_per_op": "ns_per_op"}
    rss_fields = {"peak_rss": "peak_rss", "end_rss": "end_rss"}
    med_fields = ["faults", "kernel_ms", "user_ms", "p381_large_cache_hits_delta",
                  "seg_released", "seg_reserved", "anon_huge_peak",
                  "thp_advised_bytes_delta", "peak_rss", "end_rss"]

    def meds(lab):
        return {f: median([r[f] for r in by_lab[lab]]) for f in med_fields}

    med = {lab: meds(lab) for lab in LABELS}

    for lab in ["cache512m", "cache1g", "cache2g"]:
        row = {"scenario": scenario, "label": lab, "host": host}
        row["ns_per_op_median"] = median([r["ns_per_op"] for r in by_lab[lab]])
        for base_lab in ("mi", "b"):
            t = [r["ns_per_op"] for r in by_lab[lab]]
            b = [r["ns_per_op"] for r in by_lab[base_lab]]
            st = paired_log_ratio_stats(t, b)
            pre = "vs_" + base_lab
            if st is None:
                fail("%s %s: paired timing vs %s unavailable" % (scenario, lab, base_lab))
                continue
            row[pre + "_timing_n"] = st["n"]
            row[pre + "_timing_geo_mean_ratio"] = st["geo_mean_ratio"]
            row[pre + "_timing_log_stdev"] = st["log_stdev"]
            row[pre + "_timing_ci95_low"] = st["ci_low"]
            row[pre + "_timing_ci95_high"] = st["ci_high"]
        for fname in rss_fields:
            tmed = med[lab][fname]
            bmed = med["b"][fname]
            row[fname + "_median_bytes"] = tmed
            row[fname + "_over_b_ratio"] = (tmed / bmed) if bmed else None
            row[fname + "_over_b_delta_mib"] = ((tmed - bmed) / (1024 * 1024)) \
                if (tmed is not None and bmed is not None) else None
            row[fname + "_median_mib"] = tmed / (1024 * 1024) if tmed is not None else None
            row[fname + "_b_median_mib"] = bmed / (1024 * 1024) if bmed is not None else None
        for f in med_fields:
            row[f + "_median"] = med[lab][f]
        # timing criterion (design §5)
        if scenario == "large_dense":
            key = "vs_mi_timing_ci95_high"
            crit = row.get(key)
            row["timing_criterion"] = (crit is not None and crit <= 1.10)
            row["timing_criterion_axis"] = "vs_mi_ci_high<=1.10"
        else:
            key = "vs_b_timing_ci95_high"
            crit = row.get(key)
            row["timing_criterion"] = (crit is not None and crit <= 1.00)
            row["timing_criterion_axis"] = "vs_b_ci_high<=1.00"
        # peak RSS owner breach: ratio>1.10 AND delta>64 MiB
        pk_r, pk_d = row["peak_rss_over_b_ratio"], row["peak_rss_over_b_delta_mib"]
        row["peak_rss_breach"] = bool(pk_r is not None and pk_d is not None
                                      and pk_r > 1.10 and pk_d > 64.0)
        # end RSS: same thresholds, informational only
        en_r, en_d = row["end_rss_over_b_ratio"], row["end_rss_over_b_delta_mib"]
        row["end_rss_breach_informational"] = bool(en_r is not None and en_d is not None
                                                   and en_r > 1.10 and en_d > 64.0)
        row["timing_pass_no_breach"] = bool(row["timing_criterion"]
                                            and not row["peak_rss_breach"])
        # GO-candidate: timing passes and no peak breach; any breach -> not GO
        row["go_candidate"] = bool(row["timing_pass_no_breach"])
        rows.append(row)
    return rows


MI_TEXT_FIELDS = [f + "_median" for f in
                  ["faults", "kernel_ms", "user_ms", "p381_large_cache_hits_delta",
                   "seg_released", "seg_reserved", "anon_huge_peak",
                   "thp_advised_bytes_delta"]]


def baseline_rows(scenario, seen, host):
    """Baseline rows for b and mi (medians only, nulls for MI-only config fields)."""
    rows = []
    for lab in ("b", "mi"):
        recs = [seen[(rep, lab)] for rep in range(1, REPS + 1)]
        row = {"scenario": scenario, "label": lab, "host": host}
        row["ns_per_op_median"] = median([r["ns_per_op"] for r in recs])
        for f in ("peak_rss", "end_rss"):
            m = median([r[f] for r in recs])
            row[f + "_median_bytes"] = m
            row[f + "_median_mib"] = m / (1024 * 1024) if m is not None else None
        for f in MI_TEXT_FIELDS:
            raw = f[:-len("_median")]  # MI_TEXT_FIELDS keys carry the _median suffix
            row[f] = median([r.get(raw) for r in recs
                             if isinstance(r.get(raw), (int, float))])
        row["timing_criterion"] = None
        row["peak_rss_breach"] = False
        row["end_rss_breach_informational"] = False
        row["go_candidate"] = None
        rows.append(row)
    return rows


def fmt_ratio(x):
    return "" if x is None else "%.6f" % x


def fmt_mib(x):
    return "" if x is None else "%.3f" % x


def build_tables(all_rows, hosts):
    out = []
    out.append("<!-- generated by docs/perf/p381/p381_results_digest.py; do not edit -->")
    out.append("")
    out.append("# P381 slot %s results (commit %s)" % (RUN_ID, SLOT_SHA))
    out.append("")
    out.append("## Hosts per scenario")
    out.append("")
    out.append("| scenario | host |")
    out.append("|---|---|")
    for s in SCENARIOS:
        out.append("| %s | %s |" % (s, hosts[s]))
    out.append("")
    out.append("## Paired timing ratios (geometric mean of per-rep ratios, n=%d, 95%% t CI df=9)" % N_REPS)
    out.append("")
    for base in ("mi", "b"):
        out.append("### treatment vs %s" % base)
        out.append("")
        out.append("| scenario | label | n (num/den reps) | geo-mean ratio | 95% CI low | 95% CI high | log stdev |")
        out.append("|---|---|---|---|---|---|---|")
        for s in SCENARIOS:
            for r in all_rows[s]:
                if r["label"] in ("b", "mi"):
                    continue
                k = "vs_%s_timing_geo_mean_ratio" % base
                n = r.get("vs_%s_timing_n" % base, "")
                out.append("| %s | %s | %d/%d | %s | %s | %s | %s |" % (
                    s, r["label"], n, N_REPS,
                    fmt_ratio(r[k]),
                    fmt_ratio(r["vs_%s_timing_ci95_low" % base]),
                    fmt_ratio(r["vs_%s_timing_ci95_high" % base]),
                    "%.6f" % r["vs_%s_timing_log_stdev" % base]))
        out.append("")
    out.append("## RSS medians (per label, bytes and MiB)")
    out.append("")
    out.append("| scenario | label | peak_rss MiB | end_rss MiB | peak/b ratio | peak/b delta MiB | end/b ratio | end/b delta MiB |")
    out.append("|---|---|---|---|---|---|---|---|")
    for s in SCENARIOS:
        for r in all_rows[s]:
            pr = r.get("peak_rss_over_b_ratio")
            pd = r.get("peak_rss_over_b_delta_mib")
            er = r.get("end_rss_over_b_ratio")
            ed = r.get("end_rss_over_b_delta_mib")
            out.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                s, r["label"], fmt_mib(r.get("peak_rss_median_mib")),
                fmt_mib(r.get("end_rss_median_mib")),
                fmt_ratio(pr), fmt_mib(pd), fmt_ratio(er), fmt_mib(ed)))
    out.append("")
    out.append("## Required medians")
    out.append("")
    out.append("| scenario | label | faults | kernel_ms | user_ms | large_cache_hits_delta | seg_released | seg_reserved | anon_huge_peak | thp_advised_bytes_delta |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    for s in SCENARIOS:
        for r in all_rows[s]:
            cells = []
            for f in MI_TEXT_FIELDS:
                v = r.get(f)
                cells.append("" if v is None else ("%.1f" % v))
            out.append("| %s | %s | %s |" % (s, r["label"], " | ".join(cells)))
    out.append("")
    out.append("## Criteria and GO-candidate flags (design §5)")
    out.append("")
    out.append("Timing criterion: large_dense upper treatment/mi CI <= 1.10;"
               " all other scenarios upper treatment/b CI <= 1.00.")
    out.append("Peak RSS owner breach: median ratio > 1.10 AND median delta > 64 MiB.")
    out.append("End RSS breach: same thresholds, informational only (not an owner criterion).")
    out.append("")
    out.append("| scenario | label | criterion axis | timing pass | peak breach | end breach (info) | GO-candidate |")
    out.append("|---|---|---|---|---|---|---|")
    for s in SCENARIOS:
        for r in all_rows[s]:
            if r["label"] in ("b", "mi"):
                continue
            out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                s, r["label"], r.get("timing_criterion_axis", ""),
                "yes" if r["timing_criterion"] else "no",
                "yes" if r["peak_rss_breach"] else "no",
                "yes" if r["end_rss_breach_informational"] else "no",
                "yes" if r["go_candidate"] else "no"))
    out.append("")
    out.append("## GO-candidate by label across all five scenarios")
    out.append("")
    out.append("| label | scenarios GO | verdict |")
    out.append("|---|---|---|")
    for lab in ("cache512m", "cache1g", "cache2g"):
        per = {s: next(r for r in all_rows[s] if r["label"] == lab) for s in SCENARIOS}
        all_go = all(per[s]["go_candidate"] for s in SCENARIOS)
        n_go = sum(1 for s in SCENARIOS if per[s]["go_candidate"])
        out.append("| %s | %d/5 | %s |" % (lab, n_go, "GO-candidate (all scenarios)"
                                           if all_go else "NOT GO-candidate"))
    out.append("")
    return "\n".join(out) + "\n"


CSV_FIELDS = [
    "commit_sha", "run_id", "host", "scenario", "label",
    "vs_mi_timing_n", "vs_mi_timing_geo_mean_ratio", "vs_mi_timing_log_stdev",
    "vs_mi_timing_ci95_low", "vs_mi_timing_ci95_high",
    "vs_b_timing_n", "vs_b_timing_geo_mean_ratio", "vs_b_timing_log_stdev",
    "vs_b_timing_ci95_low", "vs_b_timing_ci95_high",
    "ns_per_op_median",
    "peak_rss_median_bytes", "peak_rss_median_mib",
    "peak_rss_over_b_ratio", "peak_rss_over_b_delta_mib",
    "end_rss_median_bytes", "end_rss_median_mib",
    "end_rss_over_b_ratio", "end_rss_over_b_delta_mib",
    "faults_median", "kernel_ms_median", "user_ms_median",
    "p381_large_cache_hits_delta_median", "seg_released_median",
    "seg_reserved_median", "anon_huge_peak_median", "thp_advised_bytes_delta_median",
    "timing_criterion_axis", "timing_criterion", "peak_rss_breach",
    "end_rss_breach_informational", "go_candidate",
]


def build_csv(all_rows):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore")
    w.writeheader()
    for s in SCENARIOS:
        for r in all_rows[s]:
            row = dict(r)
            row["commit_sha"] = SLOT_SHA
            row["run_id"] = RUN_ID
            w.writerow(row)
    return buf.getvalue()


def _recompute_checks(all_rows, raw_seen):
    """Recompute every displayed headline ratio from the underlying paired data."""
    for s in SCENARIOS:
        seen = raw_seen[s]
        for lab in ("cache512m", "cache1g", "cache2g"):
            row = next(r for r in all_rows[s] if r["label"] == lab)
            for base in ("mi", "b"):
                t = [seen[(rep, lab)]["ns_per_op"] for rep in range(1, REPS + 1)]
                b = [seen[(rep, base)]["ns_per_op"] for rep in range(1, REPS + 1)]
                logs = [math.log(x / y) for x, y in zip(t, b)]
                gm = math.exp(mean(logs))
                shown = row["vs_%s_timing_geo_mean_ratio" % base]
                assert abs(gm - shown) < 1e-12, "timing ratio mismatch %s %s vs %s" % (s, lab, base)
                half = TCRIT_DF9 * stdev_sample(logs) / math.sqrt(len(logs))
                assert abs(math.exp(mean(logs) - half) - row["vs_%s_timing_ci95_low" % base]) < 1e-12
                assert abs(math.exp(mean(logs) + half) - row["vs_%s_timing_ci95_high" % base]) < 1e-12
            for fname in ("peak_rss", "end_rss"):
                tmed = median([seen[(rep, lab)][fname] for rep in range(1, REPS + 1)])
                bmed = median([seen[(rep, "b")][fname] for rep in range(1, REPS + 1)])
                assert abs(tmed / bmed - row[fname + "_over_b_ratio"]) < 1e-12, \
                    "%s ratio mismatch %s %s" % (fname, s, lab)
                assert abs((tmed - bmed) / (1024 * 1024) - row[fname + "_over_b_delta_mib"]) < 1e-9


def self_check():
    """Synthetic exactly-solvable paired sample + mispaired counterexample."""
    base = [100.0 * (1.1 ** i) for i in range(N_REPS)]
    treat = [x * (0.5 if i % 2 == 0 else 0.6) for i, x in enumerate(base)]
    st = paired_log_ratio_stats(treat, base)
    assert st is not None
    gm = st["geo_mean_ratio"]
    assert abs(gm - math.sqrt(0.5 * 0.6)) < 1e-12, gm  # alternating 0.5/0.6 factors
    # constant-factor sample: log stdev 0, CI collapses to the point estimate
    st_const = paired_log_ratio_stats([x * 0.5 for x in base], base)
    assert st_const["log_stdev"] == 0.0
    assert abs(st_const["ci_low"] - 0.5) < 1e-12 and abs(st_const["ci_high"] - 0.5) < 1e-12
    # deliberately mispaired: corrupt one paired base value; answer must change
    # (note: a mere permutation of base leaves the geo-mean unchanged, so use
    # an actual value corruption to prove pairing dependence)
    bad_base = [x * 1.5 if i == 3 else x for i, x in enumerate(base)]
    st_bad = paired_log_ratio_stats(treat, bad_base)
    assert abs(st_bad["geo_mean_ratio"] - gm) > 1e-9
    # median sanity
    assert median([3, 1, 2]) == 2 and median([4, 1, 3, 2]) == 2.5


def main(argv=None):
    ap = argparse.ArgumentParser(description="P381 results digest")
    ap.add_argument("--results-dir", required=True)
    ap.add_argument("--output-csv", required=True)
    ap.add_argument("--output-md", required=True)
    args = ap.parse_args(argv)

    self_check()

    all_rows = {}
    raw_seen = {}
    hosts = {}
    for s in SCENARIOS:
        d = os.path.join(args.results_dir, s)
        raw_path = os.path.join(d, "raw.jsonl")
        if not os.path.isfile(raw_path):
            gz = raw_path + ".gz"
            if os.path.isfile(gz):
                raw_path = gz
            else:
                fail("missing raw source for scenario %s" % s)
                continue
        recs = load_records(raw_path)
        machine = parse_machine_txt(os.path.join(d, "machine.txt"))
        bin_sha = parse_bin_sha256(os.path.join(d, "bin.sha256"), s)
        if bin_sha:
            # evidence check only: it is a 64-hex artifact checksum, never equated
            # to the git commit SHA (artifact format does not prove that).
            if bin_sha == SLOT_SHA:
                warn("%s: bin.sha256 hex equals slot SHA; treat as coincidence" % s)
        print("host[%s]: %s" % (s, machine.get("host")), file=sys.stderr)
        seen = validate_job(s, recs, machine, bin_sha)
        raw_seen[s] = seen
        hosts[s] = machine.get("host") or "unknown"
        all_rows[s] = scenario_stats(s, seen, hosts[s]) + baseline_rows(s, seen, hosts[s])

    if _errors:
        for e in _errors:
            print("ERROR: %s" % e, file=sys.stderr)
        return 1

    _recompute_checks(all_rows, raw_seen)
    csv_text = build_csv(all_rows)
    md_text = build_tables(all_rows, hosts)
    with open(args.output_csv, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text)
    with open(args.output_md, "w", encoding="utf-8", newline="") as f:
        f.write(md_text)
    sys.stdout.write(md_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
