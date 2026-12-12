#!/usr/bin/env python3
"""P422 results digest — recomputes every reported figure from exclusively
committed `raw.jsonl.gz` records in docs/perf/p422/results. Never reads
`p422_summary.md`. Stdlib only; run as `python -B -I` and creates no cache.

Usage:
  python -B -I docs/perf/p422/p422_results_digest.py
      Validates all three jobs, recomputes the metrics, prints the generated
      Markdown block and writes docs/perf/P422_IDLE_RELEASE_RESULTS_summary.csv.
  python -B -I docs/perf/p422/p422_results_digest.py --check-report docs/perf/P422_IDLE_RELEASE_RESULTS.md
      Regenerates the block and verifies it matches the report's embedded
      generated block byte-for-byte (exit 1 on mismatch).

Fail-closed validation (mirror of docs/perf/p422/p422_slot_validator.py):
exactly the three configured jobs; record counts and arm grids (7x10, 7x10,
4x10; each rep carries each arm once); scenario and arm vs cell; one binary
SHA-256 within each job; per-arm requested/resolved config identity fields
exactly as the judge records them; interval_zero_conflicts_delta == 0; release
oracles (treatments >= 1 confirmed native idle release in the single-op window
[b2, b3); every Lazy control and the heap-less mi arm zero whole-run idle
events; no-pause control C zero whole-run idle events; the digest additionally
prints that explicit computed aggregate zero in the no-pause job section).
Statistics: paired
per-rep log-ratio geometric mean, two-sided 95% Student-t, df = n - 1
(TCRIT_DF9 = 2.262157 for n = 10). Memory guards: median treatment vs median
same-profile control, breach iff ratio > 1.10 AND delta > 64 MiB, applied
independently to root peak_rss and idle_protocol.rss_bytes[1] (post-pause).
Checkpoint comparison for the paused `large_dense_idle1` job uses `rss_bytes`
indices [0, 1, 2] as ck1 before pause, ck2 after pause before the operation,
and ck3 after operation before free; every value used must be within 10 MiB
through 64 GiB. It reports median treatment/control RSS at all checkpoints, paired
(ck3-ck2) treatment-minus-control median/min/max, negative pair count, the ck3
difference of group medians (treatment median minus control median), not the
median of paired ck3 differences, and the signed median paired delta divided by
control ck2 median with numerator and denominator explicit. The operation is
an 8 MiB allocate/write, so the paired RSS delta is whole-operation net RSS,
not released bytes. Self-check asserts fixed-scale synthetic medians/deltas to
catch byte/MiB scaling and ck2/ck3 index substitutions. Percent output always
prints numerator and denominator. Guard-table ratios are explicitly unitless
(median treatment / median control) and both medians are printed in explicit
MiB columns. Absolute paired medians (treatment and its SAME-PROFILE
control, within one job) are emitted in explicit units: dense medians in ns/op,
post-pause op medians in ms/op. Ratio table column headers are explicitly unitless.
"""

import csv
import gzip
import hashlib
import json
import math
import os
import statistics
import sys

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
REPORT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "P422_IDLE_RELEASE_RESULTS.md")
CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "P422_IDLE_RELEASE_RESULTS_summary.csv")

SLOT_COMMIT = "3530994585bdf65a5b61be065bb910f4b741e7ae"
BASE_COMMIT = "4de422a44ea328f6e92a7c801269950c8c03fea1"
RUN_ID = "48713206832"
FEATURES = ("alloc-global alloc-xthread alloc-decommit fastbin "
            "alloc-segment-directory primordial-lazy-commit small-pool-adaptive "
            "large-cache-extended large-cache-idle-release internals bench-internals")
# OS label source: Linux is INFERRED, not taken from machine.txt. machine.txt
# itself records only CPU, THP mode and MemTotal; the Linux/ubuntu attribution
# comes from the slot workflow (runs-on: ubuntu-latest) and the slot's /proc
# and /sys-based collection. Exact kernel/distro is NOT recorded anywhere in
# the artifacts.
OS_LABEL = "Linux (GitHub-hosted ubuntu runner; slot yml runs-on: ubuntu-latest)"
# Explicit provenance for the summary CSV: the OS/Linux attribution is INFERRED
# from the slot workflow + proc/sys collection, never from machine.txt.
OS_PROVENANCE = ("inferred: slot yml runs-on ubuntu-latest + /proc,/sys-based "
                 "collection; machine.txt does not record OS")

TCRIT_DF9 = 2.262157  # two-sided 95% Student-t, df = 9 (n = 10 pairs)
MIB = 1024 * 1024
REPS = 10
MIN_CHECKPOINT_RSS = 10 * MIB
MAX_CHECKPOINT_RSS = 64 * 1024 * MIB
DENSE_TIME_BOUND = 1.10
POST_PAUSE_TIME_BOUND = 2.00
GUARD_RATIO_BOUND = 1.10
GUARD_DELTA_MIB_BOUND = 64.0
POST_PAUSE_BYTES = 8388608
PAUSE_MS = 1500

IDLE_ARMS = ["sefer", "sefer_idle1", "sefer_cache1g", "sefer_cache1g_idle1",
             "sefer_cache2g", "sefer_cache2g_idle1", "mi"]
BASELINE_ARMS = ["sefer", "sefer_cache1g", "sefer_cache2g", "mi"]
PAIRED_CONTROL = {"sefer_idle1": "sefer", "sefer_cache1g_idle1": "sefer_cache1g",
                  "sefer_cache2g_idle1": "sefer_cache2g"}
ARM_KIND = {"sefer": "lazy_control", "mi": "mi_context_no_sefer_heap",
            "sefer_idle1": "idle_treatment", "sefer_cache1g": "lazy_control_cache1g",
            "sefer_cache1g_idle1": "idle_treatment",
            "sefer_cache2g": "lazy_control_cache2g",
            "sefer_cache2g_idle1": "idle_treatment"}
CACHE_PROFILE = {"sefer": "none", "mi": "none", "sefer_idle1": "default_budget",
                 "sefer_cache1g": "cache1g", "sefer_cache1g_idle1": "cache1g",
                 "sefer_cache2g": "cache2g", "sefer_cache2g_idle1": "cache2g"}
EXPECTED_CONFIG = {
    "sefer": dict(raw_budget=None, raw_headroom=None, req_mode="Lazy",
                  saved=256 * MIB, effective=256 * MIB, headroom=256 * MIB,
                  decay_interval_ms=1000, decay_rate_bp=1000, reuse_factor=2),
    "sefer_idle1": dict(raw_budget=None, raw_headroom=None, req_mode="IdleRelease",
                        saved=256 * MIB, effective=256 * MIB, headroom=256 * MIB,
                        decay_interval_ms=1000, decay_rate_bp=1000, reuse_factor=2),
    "sefer_cache1g": dict(raw_budget=1 << 30, raw_headroom=1 << 30, req_mode="Lazy",
                          saved=1 << 30, effective=1 << 30, headroom=1 << 30,
                          decay_interval_ms=1000, decay_rate_bp=1000, reuse_factor=2),
    "sefer_cache1g_idle1": dict(raw_budget=1 << 30, raw_headroom=1 << 30,
                                req_mode="IdleRelease", saved=1 << 30,
                                effective=1 << 30, headroom=1 << 30,
                                decay_interval_ms=1000, decay_rate_bp=1000,
                                reuse_factor=2),
    "sefer_cache2g": dict(raw_budget=2 << 30, raw_headroom=2 << 30, req_mode="Lazy",
                          saved=2 << 30, effective=2 << 30, headroom=2 << 30,
                          decay_interval_ms=1000, decay_rate_bp=1000, reuse_factor=2),
    "sefer_cache2g_idle1": dict(raw_budget=2 << 30, raw_headroom=2 << 30,
                                req_mode="IdleRelease", saved=2 << 30,
                                effective=2 << 30, headroom=2 << 30,
                                decay_interval_ms=1000, decay_rate_bp=1000,
                                reuse_factor=2),
    # The mi arm has no sefer heap: config fields are null/zero there and no
    # values are invented for them.
    "mi": dict(raw_budget=None, raw_headroom=None, req_mode=None, saved=None,
               effective=None, headroom=0, decay_interval_ms=0, decay_rate_bp=0,
               reuse_factor=0),
}

JOBS = [
    ("large_dense_idle1", "idle", IDLE_ARMS, 70),
    ("large_dense_idle1_nopause", "idle", IDLE_ARMS, 70),
    ("large_dense", "baseline", BASELINE_ARMS, 40),
]

CSV_FIELDS = ["job", "kind", "slot_commit", "base_commit", "ci_run", "reps",
              "cpu", "os", "os_provenance", "features", "binary_sha256",
              "comparison", "geo_mean_ratio",
              "ci_lower", "ci_upper", "crit_flag", "flag_name",
              "median_dense_ns_per_op_treatment", "median_dense_ns_per_op_control",
              "median_post_pause_ms_per_op_treatment",
              "median_post_pause_ms_per_op_control",
              "median_treatment_bytes", "median_control_bytes",
              "median_treatment_mib", "median_control_mib", "guard_ratio",
              "guard_delta_mib", "guard_breach", "release_ok",
              "confirmed_op_window_total", "attempted_op_window_events",
              "usable_op_window_bytes", "whole_run_attempted_events",
              "whole_run_usable_bytes",
              "ck1_median_treatment_mib", "ck1_median_control_mib",
              "ck2_median_treatment_mib", "ck2_median_control_mib",
              "ck3_median_treatment_mib", "ck3_median_control_mib",
              "paired_ck3_minus_ck2_delta_median_mib",
              "paired_ck3_minus_ck2_delta_min_mib",
              "paired_ck3_minus_ck2_delta_max_mib",
              "paired_ck3_minus_ck2_negative_count",
              "ck3_treatment_median_minus_control_median_mib",
              "paired_delta_over_control_ck2_median_percent",
              "paired_delta_percent_numerator_mib",
              "paired_delta_percent_denominator_control_ck2_mib"]
"""
The summary CSV additionally carries constant `features` and `os_provenance`
columns: features is the exact slot feature string; os_provenance states the
OS/Linux is inferred (ubuntu-latest workflow + /proc,/sys collection), not
from machine.txt.
"""


def die(msg):
    sys.exit(f"p422 digest: {msg}")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _u64(v):
    return _num(v) and v >= 0 and float(v).is_integer()


def _sha256_of_gzip_content(path):
    h = hashlib.sha256()
    with gzip.open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_gzip_sha(scenario, gz_name, sidecar_name):
    """Fail closed: the uncompressed gzip content must match the neighboring
    sidecar (raw.jsonl.sha256 / smoke.jsonl.sha256)."""
    d = os.path.join(RESULTS_DIR, scenario)
    sidecar = os.path.join(d, sidecar_name)
    try:
        lines = [ln for ln in open(sidecar, encoding="utf-8").read().splitlines()
                 if ln.strip()]
    except OSError as e:
        die(f"{scenario}: cannot read sidecar {sidecar_name}: {e}")
    if len(lines) != 1:
        die(f"{scenario}: {sidecar_name} must carry exactly one hash line")
    parts = lines[0].split()
    if len(parts) != 2 or len(parts[0]) != 64 or \
            any(c not in "0123456789abcdef" for c in parts[0]):
        die(f"{scenario}: malformed {sidecar_name}: {lines[0]!r}")
    actual = _sha256_of_gzip_content(os.path.join(d, gz_name))
    if actual != parts[0]:
        die(f"{scenario}: {gz_name} uncompressed SHA-256 {actual} != "
            f"{sidecar_name} {parts[0]}")
    return actual


def validate_machine_identity(scenario, machine):
    """Fail closed: machine.txt must record this scenario and the recorded
    git HEAD must equal SLOT_COMMIT (per-job host/commit identity)."""
    got = {}
    for ln in machine.splitlines():
        for key in ("scenario", "git HEAD"):
            if ln.startswith(key + ":"):
                got[key] = ln.split(":", 1)[1].strip()
    if got.get("scenario") != scenario:
        die(f"{scenario}: machine.txt scenario {got.get('scenario')!r} != {scenario!r}")
    if got.get("git HEAD") != SLOT_COMMIT:
        die(f"{scenario}: machine.txt git HEAD {got.get('git HEAD')!r} "
            f"!= SLOT_COMMIT {SLOT_COMMIT}")


def load_job(scenario):
    d = os.path.join(RESULTS_DIR, scenario)
    raw_sha = _verify_gzip_sha(scenario, "raw.jsonl.gz", "raw.jsonl.sha256")
    smoke_sha = _verify_gzip_sha(scenario, "smoke.jsonl.gz", "smoke.jsonl.sha256")
    path = os.path.join(d, "raw.jsonl.gz")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    with gzip.open(os.path.join(d, "smoke.jsonl.gz"), "rt", encoding="utf-8") as f:
        smoke = [json.loads(ln) for ln in f if ln.strip()]
    machine = open(os.path.join(d, "machine.txt"), encoding="utf-8").read()
    validate_machine_identity(scenario, machine)
    sha_lines = [ln for ln in open(os.path.join(d, "bin.sha256"),
                                   encoding="utf-8").read().splitlines() if ln.strip()]
    return recs, smoke, machine, sha_lines, path, raw_sha, smoke_sha


def validate_job(scenario, kind, arms, expected_records, recs, smoke, sha_lines):
    if len(recs) != expected_records:
        die(f"{scenario}: expected {expected_records} records, got {len(recs)}")
    if len(sha_lines) != 1:
        die(f"{scenario}: bin.sha256 must carry exactly one judge binary SHA, "
            f"got {len(sha_lines)} lines")
    binary_sha = sha_lines[0].split()[0]
    if len(binary_sha) != 64 or any(c not in "0123456789abcdef" for c in binary_sha):
        die(f"{scenario}: bin.sha256 is not a 40/64-hex SHA-256 line: {sha_lines[0]!r}")
    by = {}
    for r in recs:
        rep, arm = r.get("rep"), r.get("arm")
        if not isinstance(rep, int) or not 1 <= rep <= REPS:
            die(f"{scenario}: bad rep {rep!r}")
        if arm not in arms:
            die(f"{scenario}: unexpected arm {arm!r} (grid is {arms})")
        if r.get("scenario") != scenario:
            die(f"{scenario}: record scenario {r.get('scenario')!r} != cell {scenario!r}")
        if r.get("seed") != 1:
            die(f"{scenario} rep={rep} arm={arm}: seed must be 1")
        for k in ("ops", "ns_per_op", "peak_rss"):
            if not _num(r.get(k)) or r[k] <= 0:
                die(f"{scenario} rep={rep} arm={arm}: {k} must be positive")
        for k in ("end_rss", "checksum"):
            if not _num(r.get(k)):
                die(f"{scenario} rep={rep} arm={arm}: {k} must be numeric")
        if (rep, arm) in by:
            die(f"{scenario}: duplicate (rep, arm) = {(rep, arm)}")
        by[(rep, arm)] = r
    for rep in range(1, REPS + 1):
        for arm in arms:
            if (rep, arm) not in by:
                die(f"{scenario}: missing record rep={rep} arm={arm}")
    # One checksum/ops grid per job (identical workload in every arm).
    if len({r["checksum"] for r in recs}) != 1 or len({r["ops"] for r in recs}) != 1:
        die(f"{scenario}: checksum/ops not constant across the job")
    # Smoke set must cover exactly the arm grid.
    smoke_arms = sorted(s.get("arm") for s in smoke)
    if smoke_arms != sorted(arms):
        die(f"{scenario}: smoke arms {smoke_arms} != grid {sorted(arms)}")
    if len({s.get("scenario") for s in smoke}) != 1 or smoke[0].get("scenario") != scenario:
        die(f"{scenario}: smoke scenario mismatch")
    # Peak-RSS order-of-magnitude guard (bytes): 100 MiB .. 64 GiB.
    for r in recs:
        if not 100 * MIB <= r["peak_rss"] <= 64 * 1024 * MIB:
            die(f"{scenario} rep={r['rep']} arm={r['arm']}: peak_rss "
                f"{r['peak_rss']} outside 100 MiB..64 GiB")
        if kind == "idle":
            ip = r["idle_protocol"]
            if not ip["peak_rss_bytes"][0] or \
                    not 100 * MIB <= ip["peak_rss_bytes"][0] <= 64 * 1024 * MIB:
                die(f"{scenario} rep={r['rep']} arm={r['arm']}: peak_rss_bytes[0] "
                    f"outside 100 MiB..64 GiB")
    return by, binary_sha


def validate_config(r):
    """Requested/resolved config identity fields exactly as the judge records
    them (idle_protocol top-level block)."""
    ip = r["idle_protocol"]
    arm = r["arm"]
    exp = EXPECTED_CONFIG[arm]
    want = [("raw_requested_budget_bytes", exp["raw_budget"]),
            ("raw_requested_headroom_bytes", exp["raw_headroom"]),
            ("requested_mode", exp["req_mode"]),
            ("resolved_mode_readback", exp["req_mode"]),
            ("saved_budget_bytes", exp["saved"]),
            ("effective_budget_bytes", exp["effective"]),
            ("headroom_bytes", exp["headroom"]),
            ("decay_interval_ms", exp["decay_interval_ms"]),
            ("decay_rate_bp", exp["decay_rate_bp"]),
            ("reuse_factor", exp["reuse_factor"])]
    for key, val in want:
        if ip[key] != val:
            die(f"rep={r['rep']} arm={arm}: {key} {ip[key]!r} must be {val!r}")
    if ip["scenario_kind"] != r["scenario"]:
        die(f"rep={r['rep']} arm={arm}: scenario_kind mismatch")
    if ip["arm_kind"] != ARM_KIND[arm] or ip["cache_profile"] != CACHE_PROFILE[arm]:
        die(f"rep={r['rep']} arm={arm}: arm_kind/cache_profile mismatch")
    if ip["timing_kind"] != "instrumented_wall_ns" or ip["pause_in_op_timing"] is not False:
        die(f"rep={r['rep']} arm={arm}: timing fields mismatch")
    if ip["post_pause_op_touches_payload"] is not True:
        die(f"rep={r['rep']} arm={arm}: post_pause_op_touches_payload must be true")
    if ip["post_pause_op_bytes"] != POST_PAUSE_BYTES:
        die(f"rep={r['rep']} arm={arm}: post_pause_op_bytes must be 8 MiB")
    if ip["dense_ops"] != r["ops"] or ip["dense_checksum"] != r["checksum"]:
        die(f"rep={r['rep']} arm={arm}: dense_ops/dense_checksum != root fields")
    nopause = r["scenario"] == "large_dense_idle1_nopause"
    if ip["pause_requested_ms"] != (0 if nopause else PAUSE_MS):
        die(f"rep={r['rep']} arm={arm}: pause_requested_ms mismatch")
    if nopause and ip["pause_actual_ns"] != 0:
        die(f"rep={r['rep']} arm={arm}: no-pause control must report pause_actual_ns 0")
    if not nopause and ip["pause_actual_ns"] <= 0:
        die(f"rep={r['rep']} arm={arm}: pause_actual_ns must be positive")
    for key in ("cache_usable_bytes", "total_slots", "rss_bytes", "peak_rss_bytes"):
        arr = ip[key]
        if not (isinstance(arr, list) and len(arr) == 3 and
                all(x is None or _num(x) for x in arr)):
            die(f"rep={r['rep']} arm={arm}: {key} must be a 3-array")
    if arm == "mi":
        if ip["cache_usable_bytes"] != [None, None, None]:
            die(f"rep={r['rep']} arm=mi: cache_usable_bytes must be all null")
        if ip["resolved_mode_readback"] is not None:
            die(f"rep={r['rep']} arm=mi: resolved_mode_readback must be null")
        if ip["saved_budget_bytes"] is not None or ip["effective_budget_bytes"] is not None:
            die(f"rep={r['rep']} arm=mi: budget fields must be null (no sefer heap)")


def validate_oracle(r):
    ip = r["idle_protocol"]
    ro = ip["release_oracle"]
    arm = r["arm"]
    nopause = r["scenario"] == "large_dense_idle1_nopause"
    for key in ("idle_attempted_counter_delta", "idle_tagged_events", "idle_confirmed",
                "idle_failed_unknown", "idle_events_dense_phase",
                "idle_confirmed_dense_phase", "idle_events_single_op_window",
                "idle_confirmed_single_op_window", "idle_events_after_checkpoint3",
                "idle_confirmed_after_checkpoint3", "idle_large_events",
                "interval_zero_conflicts_delta", "fifo_admission_events",
                "lazy_decay_events", "trim_events", "unspecified_events"):
        if not _u64(ro[key]):
            die(f"rep={r['rep']} arm={arm}: release_oracle.{key} must be a "
                f"nonnegative integer")
    if ro["encoding_version"] != 2:
        die(f"rep={r['rep']} arm={arm}: release_oracle encoding_version must be 2")
    if ro["idle_attempted_counter_delta"] != ro["idle_tagged_events"]:
        die(f"rep={r['rep']} arm={arm}: attempted-counter delta != tagged events")
    if ro["interval_zero_conflicts_delta"] != 0:
        die(f"rep={r['rep']} arm={arm}: nonzero idle x interval-zero conflict delta")
    if len(ro["idle_release_usable"]) != ro["idle_tagged_events"]:
        die(f"rep={r['rep']} arm={arm}: whole-run usable list != tagged events")
    if sum(ro["idle_release_usable"]) != ro["idle_release_usable_whole_run_total"]:
        die(f"rep={r['rep']} arm={arm}: whole-run usable total mismatch")
    if len(ro["idle_release_usable_single_op_window"]) != ro["idle_events_single_op_window"]:
        die(f"rep={r['rep']} arm={arm}: op-window usable list length mismatch")
    if sum(ro["idle_release_usable_single_op_window"]) != \
            ro["idle_release_usable_single_op_window_total"]:
        die(f"rep={r['rep']} arm={arm}: op-window usable total mismatch")
    if ro["idle_release_usable_single_op_window_total"] > \
            ro["idle_release_usable_whole_run_total"]:
        die(f"rep={r['rep']} arm={arm}: op-window usable total exceeds whole-run total")
    if ro["idle_confirmed_single_op_window"] > ro["idle_events_single_op_window"]:
        die(f"rep={r['rep']} arm={arm}: confirmed > attempted in the op window")
    if nopause:
        # Control C: zero idle-cause releases over the WHOLE control run.
        if ro["idle_tagged_events"] != 0:
            die(f"rep={r['rep']} arm={arm}: no-pause control C must have zero "
                f"whole-run idle events")
    elif arm in ("sefer", "sefer_cache1g", "sefer_cache2g", "mi"):
        if ro["idle_tagged_events"] != 0:
            die(f"rep={r['rep']} arm={arm}: Lazy control/context arm must have "
                f"zero idle events")
    else:  # treatments
        if ro["idle_events_single_op_window"] < 1 or \
                ro["idle_confirmed_single_op_window"] < 1:
            die(f"rep={r['rep']} arm={arm}: treatment must have >= 1 confirmed "
                f"native idle release in the single-op window")


def geo_ci(by, reps, num, den, metric):
    def val(rep, arm):
        r = by[(rep, arm)]
        for part in metric.split("/"):
            r = r[part]
        return r
    lr = [math.log(val(rep, num) / val(rep, den)) for rep in reps]
    mean = statistics.fmean(lr)
    half = TCRIT_DF9 * statistics.stdev(lr) / math.sqrt(len(reps))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def guard(treat_vals, ctrl_vals):
    t, c = statistics.median(treat_vals), statistics.median(ctrl_vals)
    ratio, delta = t / c, (t - c) / MIB
    return ratio, delta, ratio > GUARD_RATIO_BOUND and delta > GUARD_DELTA_MIB_BOUND


def checkpoint_rss_summary(by, reps, treatment, control):
    """Summarize the paused-job checkpoints and paired operation RSS change."""
    def values(arm, checkpoint):
        out = []
        for rep in reps:
            arr = by[(rep, arm)]["idle_protocol"]["rss_bytes"]
            if not isinstance(arr, list) or len(arr) != 3:
                die(f"rep={rep} arm={arm}: rss_bytes must have ck1/ck2/ck3")
            for index, value in enumerate(arr):
                if not _u64(value) or not MIN_CHECKPOINT_RSS <= value <= MAX_CHECKPOINT_RSS:
                    die(f"rep={rep} arm={arm}: rss_bytes ck{index + 1} {value!r} "
                        "outside 10 MiB..64 GiB")
            out.append(arr[checkpoint])
        return out

    t_checkpoints = [values(treatment, ck) for ck in range(3)]
    c_checkpoints = [values(control, ck) for ck in range(3)]
    paired_deltas = [((t_checkpoints[2][i] - t_checkpoints[1][i]) -
                      (c_checkpoints[2][i] - c_checkpoints[1][i])) / MIB
                     for i in range(len(reps))]
    return {
        "treatment_medians_mib": [statistics.median(v) / MIB for v in t_checkpoints],
        "control_medians_mib": [statistics.median(v) / MIB for v in c_checkpoints],
        "paired_deltas_mib": paired_deltas,
        "paired_delta_median_mib": statistics.median(paired_deltas),
        "paired_delta_min_mib": min(paired_deltas),
        "paired_delta_max_mib": max(paired_deltas),
        "negative_count": sum(delta < 0 for delta in paired_deltas),
        "ck3_treatment_median_minus_control_median_mib": (
            statistics.median(t_checkpoints[2]) -
            statistics.median(c_checkpoints[2])) / MIB,
        "control_ck2_median_mib": statistics.median(c_checkpoints[1]) / MIB,
    }


def self_check_checkpoint_rss():
    """Catch byte/MiB scale, checkpoint-index, and accidental pairing errors."""
    mb = 1024 * 1024  # fixed fixture scale, deliberately independent of MIB
    synthetic = {
        (1, "t"): {"idle_protocol": {"rss_bytes": [20 * mb, 22 * mb, 26 * mb]}},
        (1, "c"): {"idle_protocol": {"rss_bytes": [20 * mb, 21 * mb, 29 * mb]}},
        (2, "t"): {"idle_protocol": {"rss_bytes": [22 * mb, 24 * mb, 28 * mb]}},
        (2, "c"): {"idle_protocol": {"rss_bytes": [22 * mb, 23 * mb, 23 * mb]}},
        (3, "t"): {"idle_protocol": {"rss_bytes": [24 * mb, 26 * mb, 30 * mb]}},
        (3, "c"): {"idle_protocol": {"rss_bytes": [24 * mb, 25 * mb, 25 * mb]}},
    }
    got = checkpoint_rss_summary(synthetic, [1, 2, 3], "t", "c")
    assert got["treatment_medians_mib"] == [22.0, 24.0, 28.0]
    assert got["control_medians_mib"] == [22.0, 23.0, 25.0]
    assert got["paired_delta_median_mib"] == 4.0
    # Group-median difference is 28 - 25 = 3 MiB; pairing these ck3 values
    # would instead yield median(-3, 5, 5) = 5 MiB, so accidental pairing fails.
    assert got["ck3_treatment_median_minus_control_median_mib"] == 3.0
    assert got["control_ck2_median_mib"] == 23.0


def f4(x):
    return f"{x:.4f}"


def cpu_os_from_machine(machine):
    cpu = next((ln.split(":", 1)[1].strip() for ln in machine.splitlines()
                if ln.startswith("cpu:")), "unknown")
    return cpu, OS_LABEL


def main(argv):
    check_report = None
    args = argv[1:]
    if args:
        if args[0] != "--check-report" or len(args) != 2:
            die("usage: p422_results_digest.py [--check-report REPORT.md]")
        check_report = args[1]
    self_check_checkpoint_rss()

    block, csv_rows = [], []
    treat_flags = {}
    release_ok_all = True
    job_meta = {}
    validated_shas = []
    for scenario, kind, arms, nrec in JOBS:
        recs, smoke, machine, sha_lines, path, raw_sha, smoke_sha = load_job(scenario)
        by, binary_sha = validate_job(scenario, kind, arms, nrec, recs, smoke, sha_lines)
        validated_shas.append((scenario, raw_sha, smoke_sha))
        for r in recs:
            if kind == "idle":
                if not isinstance(r.get("idle_protocol"), dict):
                    die(f"{scenario} rep={r['rep']} arm={r['arm']}: missing idle_protocol")
                validate_config(r)
                validate_oracle(r)
            elif isinstance(r.get("idle_protocol"), dict):
                die(f"{scenario}: baseline record unexpectedly carries idle_protocol")
        reps = list(range(1, REPS + 1))
        cpu, os_label = cpu_os_from_machine(machine)
        job_meta[scenario] = dict(kind=kind, arms=arms, cpu=cpu, os=os_label,
                                  binary_sha=binary_sha, path=path)
        treatments = [a for a in arms if a.endswith("_idle1")]

        block.append(f"### {scenario} ({kind} job: {REPS} paired reps x {len(arms)} arms, "
                     f"one host, one binary)")
        block.append("")
        block.append(f"- cpu: {cpu}; os: {os_label}")
        block.append(f"- judge binary SHA-256: `{binary_sha}`")
        block.append("")

        if kind == "idle":
            nopause = scenario.endswith("nopause")
            block.append("Paired per-rep log-ratio geometric mean (UNITLESS "
                         "ratios), two-sided 95% "
                         f"Student-t (df = 9, n = 10; critical t(df=9, two-sided "
                         f"95%) = {TCRIT_DF9:.6f}), treatment vs its SAME-PROFILE "
                         "Lazy control inside this job. Absolute paired medians are "
                         "also printed in explicit units (dense ns/op; post-pause op "
                         "ms/op), treatment vs same-profile control. Preregistered "
                         "flags: dense "
                         "ns_per_op upper <= 1.10; post-pause single-op upper <= 2.00 "
                         "(above 2.00 escalates, not GO)."
                         if not nopause else
                         "No-pause control C (control C job): same arms, no pause; "
                         "carries no timing criterion. Judge fail-closed oracle: zero "
                         "idle-cause releases over the WHOLE control run.")
            block.append("")
            if not nopause:
                block.append("| treatment | paired control | dense ns_per_op ratio (unitless) [95% CI] | dense upper<=1.10 | treatment median dense (ns/op) | control median dense (ns/op) | post-pause op ratio (unitless) [95% CI] | post-pause upper<=2.00 | treatment median post-pause op (ms/op) | control median post-pause op (ms/op) |")
                block.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
                for t in treatments:
                    c = PAIRED_CONTROL[t]
                    d = geo_ci(by, reps, t, c, "ns_per_op")
                    o = geo_ci(by, reps, t, c, "idle_protocol/post_pause_op_ns")
                    d_med = statistics.median([by[(r, t)]["ns_per_op"] for r in reps])
                    c_med = statistics.median([by[(r, c)]["ns_per_op"] for r in reps])
                    t_ms = statistics.median(
                        [by[(r, t)]["idle_protocol"]["post_pause_op_ns"] for r in reps]) / 1e6
                    c_ms = statistics.median(
                        [by[(r, c)]["idle_protocol"]["post_pause_op_ns"] for r in reps]) / 1e6
                    d_ok, o_ok = d[2] <= DENSE_TIME_BOUND, o[2] <= POST_PAUSE_TIME_BOUND
                    treat_flags[(scenario, t)] = dict(time_dense_ok=d_ok,
                                                      post_pause_op_ok=o_ok)
                    block.append(f"| {t} | {c} | {f4(d[0])} [{f4(d[1])}; {f4(d[2])}] "
                                 f"| {'yes' if d_ok else 'no'} "
                                 f"| {d_med:.0f} | {c_med:.0f} "
                                 f"| {f4(o[0])} [{f4(o[1])}; {f4(o[2])}] "
                                 f"| {'yes' if o_ok else 'no'} "
                                 f"| {t_ms:.4f} | {c_ms:.4f} |")  # medians printed at fixed precision (ns/op integer, ms/op 4dp)
                    for name, g, flag, bound in (("dense_ns_per_op", d, d_ok, DENSE_TIME_BOUND),
                                                 ("post_pause_op_ns", o, o_ok, POST_PAUSE_TIME_BOUND)):
                        csv_rows.append(dict(
                            job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                            base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                            cpu=cpu, os=os_label, binary_sha256=binary_sha,
                            comparison=f"{t}/{c} {name}", geo_mean_ratio=g[0],
                            ci_lower=g[1], ci_upper=g[2],
                            crit_flag="yes" if flag else "no",
                            flag_name=("time_dense_ok" if name == "dense_ns_per_op"
                                       else "post_pause_op_ok"),
                            median_treatment_bytes="", median_control_bytes="",
                            median_treatment_mib="", median_control_mib="",
                            median_dense_ns_per_op_treatment=(
                                d_med if name == "dense_ns_per_op" else ""),
                            median_dense_ns_per_op_control=(
                                c_med if name == "dense_ns_per_op" else ""),
                            median_post_pause_ms_per_op_treatment=(
                                t_ms if name == "post_pause_op_ns" else ""),
                            median_post_pause_ms_per_op_control=(
                                c_ms if name == "post_pause_op_ns" else ""),
                            guard_ratio="", guard_delta_mib="",
                            guard_breach="", release_ok="",
                            confirmed_op_window_total="",
                            attempted_op_window_events="",
                            usable_op_window_bytes="",
                            whole_run_attempted_events="",
                            whole_run_usable_bytes=""))
                block.append("")
                block.append("Independent double memory guard vs SAME-PROFILE control "
                             "medians; breach iff ratio > 1.10 AND delta > 64 MiB, "
                             "applied separately to root peak_rss and post-pause RSS "
                             "(idle_protocol.rss_bytes[1], checkpoint 2). Ratios are "
                             "median treatment / median control (unitless); both "
                             "medians are shown in explicit MiB columns. Values are "
                             "rounded for display and computed from exact byte "
                             "medians — rounded outputs must not be read as exact "
                             "memory equality.")
                block.append("")
                block.append("| treatment | control | treatment median peak RSS (MiB) | control median peak RSS (MiB) | peak RSS ratio (unitless, median treatment / median control) | peak delta (MiB) | peak_rss_breach | treatment median post-pause RSS (MiB) | control median post-pause RSS (MiB) | post-pause RSS ratio (unitless, median treatment / median control) | post-pause delta (MiB) | post_pause_rss_breach |")
                block.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
                for t in treatments:
                    c = PAIRED_CONTROL[t]
                    t_peak_vals = [by[(r, t)]["peak_rss"] for r in reps]
                    c_peak_vals = [by[(r, c)]["peak_rss"] for r in reps]
                    t_post_vals = [by[(r, t)]["idle_protocol"]["rss_bytes"][1] for r in reps]
                    c_post_vals = [by[(r, c)]["idle_protocol"]["rss_bytes"][1] for r in reps]
                    pr, pd, pb = guard(t_peak_vals, c_peak_vals)
                    qr, qd, qb = guard(t_post_vals, c_post_vals)
                    t_peak_med = statistics.median(t_peak_vals)
                    c_peak_med = statistics.median(c_peak_vals)
                    t_post_med = statistics.median(t_post_vals)
                    c_post_med = statistics.median(c_post_vals)
                    treat_flags[(scenario, t)]["peak_rss_breach"] = pb
                    treat_flags[(scenario, t)]["post_pause_rss_breach"] = qb
                    block.append(f"| {t} | {c} "
                                 f"| {t_peak_med / MIB:.1f} | {c_peak_med / MIB:.1f} "
                                 f"| {f4(pr)} | {pd:.1f} | "
                                 f"{'YES' if pb else 'no'} "
                                 f"| {t_post_med / MIB:.1f} | {c_post_med / MIB:.1f} "
                                 f"| {f4(qr)} | {qd:.1f} | "
                                 f"{'YES' if qb else 'no'} |")
                    for name, ratio, delta, breach, t_med, c_med in (
                            ("peak_rss", pr, pd, pb, t_peak_med, c_peak_med),
                            ("post_pause_rss", qr, qd, qb, t_post_med, c_post_med)):
                        csv_rows.append(dict(
                            job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                            base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                            cpu=cpu, os=os_label, binary_sha256=binary_sha,
                            comparison=f"{t}/{c} {name} median guard",
                            geo_mean_ratio="", ci_lower="", ci_upper="",
                            crit_flag="", flag_name=name + "_breach",
                            median_treatment_bytes=t_med, median_control_bytes=c_med,
                            median_treatment_mib=t_med / MIB,
                            median_control_mib=c_med / MIB,
                            guard_ratio=ratio, guard_delta_mib=delta,
                            guard_breach="yes" if breach else "no", release_ok="",
                            confirmed_op_window_total="",
                            attempted_op_window_events="",
                            usable_op_window_bytes="",
                            whole_run_attempted_events="",
                            whole_run_usable_bytes=""))
                block.append("")
                block.append("Paused-job operation RSS comparison from the `large_dense_idle1` "
                             "job only. Checkpoints are ck1 before pause, ck2 after pause "
                             "before the first operation, and ck3 after that operation before "
                             "free. Each RSS checkpoint value is validated within 10 MiB..64 GiB. "
                             "The paired delta is (ck3 - ck2) treatment minus (ck3 - ck2) "
                             "control; negative means lower net RSS change in treatment. "
                             "The ck3 statistic is the treatment ck3 median minus "
                             "the control ck3 median, not the median of paired ck3 differences. "
                             "Percentage is 100 x signed median paired delta / control ck2 "
                             "median RSS (explicit numerator / denominator).")
                block.append("")
                block.append("| treatment | control | treatment median ck1 RSS (MiB) | control median ck1 RSS (MiB) | treatment median ck2 RSS (MiB) | control median ck2 RSS (MiB) | treatment median ck3 RSS (MiB) | control median ck3 RSS (MiB) | paired (ck3-ck2) treatment-control median (MiB) | min (MiB) | max (MiB) | negative pairs / 10 | difference of ck3 medians: treatment - control (MiB) | signed median paired delta / control ck2 median (numerator / denominator) = percent |")
                block.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
                for t in treatments:
                    c = PAIRED_CONTROL[t]
                    rss = checkpoint_rss_summary(by, reps, t, c)
                    tm, cm = rss["treatment_medians_mib"], rss["control_medians_mib"]
                    pct = 100 * rss["paired_delta_median_mib"] / rss["control_ck2_median_mib"]
                    block.append(f"| {t} | {c} | {tm[0]:.1f} | {cm[0]:.1f} "
                                 f"| {tm[1]:.1f} | {cm[1]:.1f} | {tm[2]:.1f} | {cm[2]:.1f} "
                                 f"| {rss['paired_delta_median_mib']:.1f} "
                                 f"| {rss['paired_delta_min_mib']:.1f} "
                                 f"| {rss['paired_delta_max_mib']:.1f} "
                                 f"| {rss['negative_count']} / {REPS} "
                                 f"| {rss['ck3_treatment_median_minus_control_median_mib']:.1f} "
                                 f"| {rss['paired_delta_median_mib']:.2f} / "
                                 f"{rss['control_ck2_median_mib']:.2f} = {pct:.2f}% |")
                    csv_rows.append(dict(
                        job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                        base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                        cpu=cpu, os=os_label, binary_sha256=binary_sha,
                        comparison=f"{t}/{c} paused operation checkpoints and paired RSS delta",
                        flag_name="paired_operation_rss",
                        ck1_median_treatment_mib=tm[0], ck1_median_control_mib=cm[0],
                        ck2_median_treatment_mib=tm[1], ck2_median_control_mib=cm[1],
                        ck3_median_treatment_mib=tm[2], ck3_median_control_mib=cm[2],
                        paired_ck3_minus_ck2_delta_median_mib=rss["paired_delta_median_mib"],
                        paired_ck3_minus_ck2_delta_min_mib=rss["paired_delta_min_mib"],
                        paired_ck3_minus_ck2_delta_max_mib=rss["paired_delta_max_mib"],
                        paired_ck3_minus_ck2_negative_count=rss["negative_count"],
                        ck3_treatment_median_minus_control_median_mib=(
                            rss["ck3_treatment_median_minus_control_median_mib"]),
                        paired_delta_over_control_ck2_median_percent=pct,
                        paired_delta_percent_numerator_mib=rss["paired_delta_median_mib"],
                        paired_delta_percent_denominator_control_ck2_mib=rss["control_ck2_median_mib"]))
                block.append("")
                block.append("Release oracle, OP-WINDOW population only: confirmed "
                             "native idle releases in the single-op window "
                             "[b2, b3) (idle_confirmed_single_op_window), and "
                             "attempted usable bytes over ALL op-window events "
                             "INCLUDING unconfirmed ones — each cell is "
                             "usable bytes / attempted op-window events "
                             "(idle_release_usable_single_op_window_total / "
                             "idle_events_single_op_window; denominator retained "
                             "in the cell). Whole-run ATTEMPTED "
                             "population (idle_tagged_events / "
                             "idle_release_usable_whole_run_total) is a DIFFERENT "
                             "population, reported in its own table, never summed "
                             "or presented beside the op-window counts as one number.")
                block.append("")
                block.append("| treatment | confirmed releases, op window [b2,b3) (total over 10 reps) | attempted usable, op window = bytes / attempted events | attempted op-window events |")
                block.append("|---|---:|---:|---:|")
                for t in treatments:
                    conf = sum(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_confirmed_single_op_window"] for r in reps)
                    usable = sum(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_release_usable_single_op_window_total"] for r in reps)
                    att = sum(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_events_single_op_window"] for r in reps)
                    ok = all(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_confirmed_single_op_window"] >= 1 for r in reps)
                    treat_flags[(scenario, t)]["release_ok"] = ok
                    release_ok_all = release_ok_all and ok
                    block.append(f"| {t} | {conf} | {usable} / {att} | {att} |")
                    csv_rows.append(dict(
                        job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                        base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                        cpu=cpu, os=os_label, binary_sha256=binary_sha,
                        comparison=f"{t} release_oracle (op-window population)",
                        geo_mean_ratio="", ci_lower="", ci_upper="", crit_flag="",
                        flag_name="release_ok",
                        median_treatment_bytes="", median_control_bytes="",
                        median_treatment_mib="", median_control_mib="",
                        guard_ratio="", guard_delta_mib="",
                        guard_breach="",
                        release_ok="yes" if ok else "no",
                        confirmed_op_window_total=conf,
                        attempted_op_window_events=att,
                        usable_op_window_bytes=usable,
                        whole_run_attempted_events="",
                        whole_run_usable_bytes=""))
                block.append("")
                block.append("WHOLE-RUN ATTEMPTED population (separate from the "
                             "op-window table above; reconciliation only):")
                block.append("")
                block.append("| treatment | whole-run attempted idle events | whole-run usable over attempts = bytes / attempted events |")
                block.append("|---|---:|---:|")
                for t in treatments:
                    ev = sum(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_tagged_events"] for r in reps)
                    us = sum(by[(r, t)]["idle_protocol"]["release_oracle"]["idle_release_usable_whole_run_total"] for r in reps)
                    block.append(f"| {t} | {ev} | {us} / {ev} |")
                    csv_rows.append(dict(
                        job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                        base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                        cpu=cpu, os=os_label, binary_sha256=binary_sha,
                        comparison=f"{t} release_oracle (whole-run attempted population)",
                        geo_mean_ratio="", ci_lower="", ci_upper="", crit_flag="",
                        flag_name="whole_run_attempted",
                        median_treatment_bytes="", median_control_bytes="",
                        median_treatment_mib="", median_control_mib="",
                        guard_ratio="", guard_delta_mib="",
                        guard_breach="", release_ok="",
                        confirmed_op_window_total="",
                        attempted_op_window_events="",
                        usable_op_window_bytes="",
                        whole_run_attempted_events=ev,
                        whole_run_usable_bytes=us))
            else:
                ev = sum(by[(r, a)]["idle_protocol"]["release_oracle"]["idle_tagged_events"]
                         for r in reps for a in arms)
                block.append(f"Control C (no-pause job), digest-computed explicit "
                             f"aggregate: whole-run idle-cause release event count "
                             f"across ALL arms of this control job = {ev} "
                             f"(judge fail-closed oracle requires 0; the count above "
                             f"is computed here from the records, not asserted).")
                block.append("")
                block.append("Context only: treatments vs the general control `sefer` "
                             "(DIFFERENT budget from the profile pairs; NOT a criterion).")
                block.append("")
                block.append("| treatment | dense ns_per_op ratio vs sefer [95% CI] | post-pause op ns ratio vs sefer [95% CI] |")
                block.append("|---|---|---|")
                for t in treatments:
                    d = geo_ci(by, reps, t, "sefer", "ns_per_op")
                    o = geo_ci(by, reps, t, "sefer", "idle_protocol/post_pause_op_ns")
                    block.append(f"| {t} | {f4(d[0])} [{f4(d[1])}; {f4(d[2])}] (unitless) "
                                 f"| {f4(o[0])} [{f4(o[1])}; {f4(o[2])}] (unitless) |")
        else:
            sefer_peak = [by[(r, "sefer")]["peak_rss"] for r in reps]
            block.append("Baseline context job on the SAME non-adaptive idle build "
                         "(large-cache-adaptive excluded): NOT P381 slot geometry; "
                         "no causal or cross-build generalization. Paired log-ratio, "
                         "df = 9. `mi` has no sefer heap and null config fields.")
            block.append("")
            block.append("| arm | ns_per_op vs sefer [95% CI] (unitless) | median peak RSS (MiB) | peak ratio vs sefer (unitless) | peak delta (MiB) | breach |")
            block.append("|---|---|---:|---:|---:|---|")
            for a in arms:
                if a == "sefer":
                    med = statistics.median(sefer_peak)
                    block.append(f"| {a} | 1.0000 [1.0000; 1.0000] | {med / MIB:.1f} | 1.0000 | 0.0 | no |")
                    continue
                pt, lo, hi = geo_ci(by, reps, a, "sefer", "ns_per_op")
                pr, pd, pb = guard([by[(r, a)]["peak_rss"] for r in reps], sefer_peak)
                med = statistics.median([by[(r, a)]["peak_rss"] for r in reps])
                block.append(f"| {a} | {f4(pt)} [{f4(lo)}; {f4(hi)}] | {med / MIB:.1f} "
                             f"| {f4(pr)} | {pd:.1f} | {'YES' if pb else 'no'} |")
                csv_rows.append(dict(
                    job=scenario, kind=kind, slot_commit=SLOT_COMMIT,
                    base_commit=BASE_COMMIT, ci_run=RUN_ID, reps=REPS,
                    cpu=cpu, os=os_label, binary_sha256=binary_sha,
                    comparison=f"{a}/sefer ns_per_op", geo_mean_ratio=pt,
                    ci_lower=lo, ci_upper=hi, crit_flag="context-only",
                    flag_name="", median_treatment_bytes=med,
                    median_control_bytes=statistics.median(sefer_peak),
                    median_treatment_mib=med / MIB,
                    median_control_mib=statistics.median(sefer_peak) / MIB,
                    guard_ratio=pr, guard_delta_mib=pd,
                    guard_breach="yes" if pb else "no", release_ok="",
                    confirmed_op_window_total="", attempted_op_window_events="",
                    usable_op_window_bytes="", whole_run_attempted_events="",
                    whole_run_usable_bytes=""))
        block.append("")


    block.append("Config identity (observed idle_protocol fields, validated per record; "
                 "values constant across all 10 reps per arm):")
    block.append("")
    block.append("| arm | raw_requested_budget_bytes | raw_requested_headroom_bytes | requested_mode | resolved_mode_readback | saved_budget_bytes | effective_budget_bytes | headroom_bytes | decay_interval_ms | decay_rate_bp | reuse_factor |")
    block.append("|---|---|---|---|---|---|---|---|---|---|---|")
    sample = {}
    for scenario, kind, arms, _n in JOBS:
        if kind != "idle":
            continue
        recs, _smoke, _machine, _sha, _path, _rs, _ss = load_job(scenario)
        for r in recs:
            sample.setdefault(r["arm"], r["idle_protocol"])
    for arm in IDLE_ARMS:
        ip = sample[arm]
        block.append("| " + " | ".join([arm] + [str(ip[k]) for k in (
            "raw_requested_budget_bytes", "raw_requested_headroom_bytes",
            "requested_mode", "resolved_mode_readback", "saved_budget_bytes",
            "effective_budget_bytes", "headroom_bytes", "decay_interval_ms",
            "decay_rate_bp", "reuse_factor")]) + " |")
    block.append("")
    block.append("Summary boolean flags (computed above, not inserted by hand):")
    block.append("")
    block.append("| job | treatment | time_dense_ok | post_pause_op_ok | peak_rss_breach | post_pause_rss_breach | release_ok |")
    block.append("|---|---|---|---|---|---|---|")
    for (scenario, t), fl in sorted(treat_flags.items()):
        block.append(f"| {scenario} | {t} "
                     f"| {'yes' if fl['time_dense_ok'] else 'no'} "
                     f"| {'yes' if fl['post_pause_op_ok'] else 'no'} "
                     f"| {'yes' if fl['peak_rss_breach'] else 'no'} "
                     f"| {'yes' if fl['post_pause_rss_breach'] else 'no'} "
                     f"| {'yes' if fl['release_ok'] else 'no'} |")
    block.append("")

    text = "\n".join(block).rstrip("\n") + "\n"
    if check_report is not None:
        rep = open(check_report, encoding="utf-8").read()
        begin = "<!-- BEGIN GENERATED P422 RESULTS (docs/perf/p422/p422_results_digest.py, verbatim) -->"
        end = "<!-- END GENERATED P422 RESULTS -->"
        i, j = rep.find(begin), rep.find(end)
        if i < 0 or j < 0 or j < i:
            die(f"--check-report: generated markers not found in {check_report}")
        embedded = rep[i + len(begin) + 1:j].rstrip("\n") + "\n"
        if embedded != text:
            sys.stderr.write("MISMATCH: report block differs from regenerated block\n")
            sys.exit(1)
        print(f"check-report ok: generated block matches {check_report} byte-for-byte")
        return

    # write CSV
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        for row in csv_rows:
            for k in CSV_FIELDS:
                row.setdefault(k, "")
            row["features"] = FEATURES
            row["os_provenance"] = OS_PROVENANCE
            w.writerow(row)
    print(f"wrote {os.path.relpath(CSV_PATH, os.getcwd())} "
          f"({len(csv_rows)} data rows); validation of all {len(JOBS)} jobs passed "
          f"(gzip SHA-256 vs sidecars, machine.txt scenario + git HEAD == "
          f"SLOT_COMMIT); " + "; ".join(f"{s}: raw={r[:12]}.. smoke={k[:12]}.."
                                        for s, r, k in validated_shas) + "; "
          f"release_ok overall: {'yes' if release_ok_all else 'no'}")
    print(text, end="")


if __name__ == "__main__":
    main(sys.argv)
