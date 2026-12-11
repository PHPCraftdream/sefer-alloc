#!/usr/bin/env python3
"""P422 idle-release slot validator (draft; NO measurement has been run).

Modes:
  KIND "idle"     — P422 idle-protocol scenarios (`large_dense_idle1`,
                    `large_dense_idle1_nopause`), arms sefer /
                    sefer_cache1g / sefer_cache2g (paired Lazy profile
                    controls) / sefer_idle1 / sefer_cache1g_idle1 /
                    sefer_cache2g_idle1 / mi. Every record MUST carry the
                    full `idle_protocol` object.
  KIND "baseline" — context job on the SAME non-adaptive idle build: the
                    unchanged `large_dense` scenario, P381 arms (sefer,
                    sefer_cache1g, sefer_cache2g, mi). Records carry the base
                    root schema only (no `idle_protocol` key).
  KIND "base"     — base-root-schema subset ONLY, arm grid read from the
                    file itself. This mode exists for read-only validation of
                    REAL committed P381/P410 records (which predate the idle
                    keys) without fabricating anything.

Base root subset (validated for every record; these keys exist on every
committed bench-internals judge record, see docs/perf/p381/results/*/raw.jsonl
and docs/perf/p410/results/*/raw.jsonl): rep (int, in range), arm, scenario,
seed == 1, scale (int, if present), ops > 0, ns_per_op > 0, peak_rss > 0,
end_rss numeric, checksum numeric. There is NO root `elapsed_ns` on any
committed record (P405 run-2 defect) and this validator never requires one;
`realloc_counters` is likewise NOT required here (the P422 build carries
`bench-internals` but the P422 slot does not gate on the realloc block —
that is P410's contract, not P422's).

Fail closed: wrong counts, missing arms/reps, duplicate (rep, arm), schema
violations, oracle inconsistencies.
"""

import json
import os
import sys

IDLE_SCENARIOS = ("large_dense_idle1", "large_dense_idle1_nopause")
BASELINE_SCENARIOS = ("large_dense",)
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
POST_PAUSE_BYTES = 8388608  # 8 MiB, fixed by the judge protocol
PAUSE_MS = 1500

ARM_KIND = {
    "sefer": "lazy_control",
    "mi": "mi_context_no_sefer_heap",
    "sefer_idle1": "idle_treatment",
    "sefer_cache1g": "lazy_control_cache1g",
    "sefer_cache1g_idle1": "idle_treatment",
    "sefer_cache2g": "lazy_control_cache2g",
    "sefer_cache2g_idle1": "idle_treatment",
}
CACHE_PROFILE = {
    "sefer": "none",
    "mi": "none",
    "sefer_idle1": "default_budget",
    "sefer_cache1g": "cache1g",
    "sefer_cache1g_idle1": "cache1g",
    "sefer_cache2g": "cache2g",
    "sefer_cache2g_idle1": "cache2g",
}

_MIB = 1024 * 1024
# Per-arm REQUEST (raw knobs + resolved request mode) and EXPECTED RESOLVED
# readback, mirroring the judge's own request configs (`arm.rs` consts and
# the `sefer` static's `LargeCacheConfig::DEFAULT` large-cache knobs) under
# the slot build (large-cache-extended ON, large-cache-adaptive OFF: an
# unset budget resolves to the finite 256 MiB extension default and the
# effective budget equals the saved one). No null placeholders: every sefer
# arm must publish requested == readback fields, and the mode requested ==
# mode readback (Lazy control vs IdleRelease treatment). The `mi` arm has no
# sefer heap: every config field is null there.
EXPECTED_CONFIG = {
    "sefer": {
        "raw_budget": None, "raw_headroom": None, "req_mode": "Lazy",
        "saved": 256 * _MIB, "effective": 256 * _MIB, "headroom": 256 * _MIB,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "sefer_idle1": {
        "raw_budget": None, "raw_headroom": None, "req_mode": "IdleRelease",
        "saved": 256 * _MIB, "effective": 256 * _MIB, "headroom": 256 * _MIB,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "sefer_cache1g": {
        "raw_budget": 1 << 30, "raw_headroom": 1 << 30, "req_mode": "Lazy",
        "saved": 1 << 30, "effective": 1 << 30, "headroom": 1 << 30,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "sefer_cache1g_idle1": {
        "raw_budget": 1 << 30, "raw_headroom": 1 << 30, "req_mode": "IdleRelease",
        "saved": 1 << 30, "effective": 1 << 30, "headroom": 1 << 30,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "sefer_cache2g": {
        "raw_budget": 2 << 30, "raw_headroom": 2 << 30, "req_mode": "Lazy",
        "saved": 2 << 30, "effective": 2 << 30, "headroom": 2 << 30,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "sefer_cache2g_idle1": {
        "raw_budget": 2 << 30, "raw_headroom": 2 << 30, "req_mode": "IdleRelease",
        "saved": 2 << 30, "effective": 2 << 30, "headroom": 2 << 30,
        "decay_interval_ms": 1000, "decay_rate_bp": 1000, "reuse_factor": 2,
    },
    "mi": {
        "raw_budget": None, "raw_headroom": None, "req_mode": None,
        "saved": None, "effective": None, "headroom": 0,
        "decay_interval_ms": 0, "decay_rate_bp": 0, "reuse_factor": 0,
    },
}

IDLE_TOP_KEYS = [
    "scenario_kind", "arm_kind", "cache_profile", "timing_kind",
    "pause_in_op_timing", "dense_phase_ns", "dense_ops", "dense_checksum",
    "pause_requested_ms", "pause_actual_ns", "post_pause_op_bytes",
    "post_pause_op_ns", "post_pause_op_touches_payload",
    "raw_requested_budget_bytes", "raw_requested_headroom_bytes",
    "requested_mode", "resolved_mode_readback",
    "saved_budget_bytes", "effective_budget_bytes",
    "headroom_bytes", "decay_interval_ms", "decay_rate_bp", "reuse_factor",
    "cache_usable_bytes", "total_slots", "rss_bytes", "peak_rss_bytes",
    "rss_delta_after_pause_bytes", "rss_delta_after_op_bytes",
    "release_oracle",
]
ORACLE_KEYS = [
    "encoding_version", "capture_boundary", "checkpoint_boundaries",
    "idle_attempted_counter_delta", "idle_tagged_events", "idle_confirmed",
    "idle_failed_unknown", "idle_events_dense_phase",
    "idle_confirmed_dense_phase", "idle_events_single_op_window",
    "idle_confirmed_single_op_window", "idle_events_after_checkpoint3",
    "idle_confirmed_after_checkpoint3", "idle_large_events",
    "idle_mapping_lengths", "idle_release_usable",
    "idle_release_usable_whole_run_total",
    "idle_release_usable_single_op_window",
    "idle_release_usable_single_op_window_total",
    "fifo_admission_events",
    "lazy_decay_events", "trim_events", "unspecified_events",
    "interval_zero_conflicts_delta",
]


def _die(msg):
    sys.exit(f"p422 validation: {msg}")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _num3(v):
    return isinstance(v, list) and len(v) == 3 and all(x is None or _num(x) for x in v)


def _u64(v):
    return _num(v) and v >= 0 and float(v).is_integer()


def validate_base(r, scenario, reps):
    """Base-root-schema subset; exactly the keys committed records carry."""
    rep = r.get("rep")
    if not isinstance(rep, int) or not 1 <= rep <= reps:
        _die(f"bad rep field: {rep!r}")
    arm = r.get("arm")
    if not isinstance(arm, str) or not arm:
        _die(f"rep={rep}: bad arm field: {arm!r}")
    if r.get("scenario") != scenario:
        _die(f"rep={rep} arm={arm}: bad scenario field: {r.get('scenario')!r}")
    if r.get("seed") != 1:
        _die(f"rep={rep} arm={arm}: seed must be 1, got {r.get('seed')!r}")
    if "scale" in r and not isinstance(r["scale"], int):
        _die(f"rep={rep} arm={arm}: scale must be an int")
    for k in ("ops", "ns_per_op", "peak_rss"):
        v = r.get(k)
        if not _num(v) or v <= 0:
            _die(f"rep={rep} arm={arm}: {k} must be a positive number, got {v!r}")
    for k in ("end_rss", "checksum"):
        v = r.get(k)
        if not _num(v):
            _die(f"rep={rep} arm={arm}: {k} must be numeric, got {v!r}")
    return arm


def validate_idle_protocol(r, scenario):
    arm = r["arm"]
    ip = r.get("idle_protocol")
    if not isinstance(ip, dict):
        _die(f"rep={r['rep']} arm={arm}: idle scenario record missing idle_protocol")
    for k in IDLE_TOP_KEYS:
        if k not in ip:
            _die(f"rep={r['rep']} arm={arm}: idle_protocol missing key {k}")
    if ip["scenario_kind"] != scenario:
        _die(f"rep={r['rep']} arm={arm}: scenario_kind {ip['scenario_kind']!r} != {scenario!r}")
    if ip["arm_kind"] != ARM_KIND[arm]:
        _die(f"rep={r['rep']} arm={arm}: arm_kind {ip['arm_kind']!r} unexpected")
    if ip["cache_profile"] != CACHE_PROFILE[arm]:
        _die(f"rep={r['rep']} arm={arm}: cache_profile {ip['cache_profile']!r} unexpected")
    if ip["timing_kind"] != "instrumented_wall_ns":
        _die(f"rep={r['rep']} arm={arm}: timing_kind must be instrumented_wall_ns")
    if ip["pause_in_op_timing"] is not False:
        _die(f"rep={r['rep']} arm={arm}: pause_in_op_timing must be false")
    if ip["post_pause_op_touches_payload"] is not True:
        _die(f"rep={r['rep']} arm={arm}: post_pause_op_touches_payload must be true")
    # Requested-vs-readback config block (EXPECTED_CONFIG above, mirroring
    # the judge's request configs and its fail-closed read-back check).
    # NO null placeholders: every sefer arm must publish requested ==
    # readback fields, and mode requested == mode readback (Lazy control vs
    # IdleRelease treatment). Nulls are legal ONLY for the heap-less mi arm.
    exp = EXPECTED_CONFIG[arm]
    if ip["raw_requested_budget_bytes"] != exp["raw_budget"]:
        _die(f"rep={r['rep']} arm={arm}: raw_requested_budget_bytes "
             f"{ip['raw_requested_budget_bytes']!r} must be {exp['raw_budget']!r}")
    if ip["raw_requested_headroom_bytes"] != exp["raw_headroom"]:
        _die(f"rep={r['rep']} arm={arm}: raw_requested_headroom_bytes "
             f"{ip['raw_requested_headroom_bytes']!r} must be {exp['raw_headroom']!r}")
    if ip["requested_mode"] != exp["req_mode"]:
        _die(f"rep={r['rep']} arm={arm}: requested_mode "
             f"{ip['requested_mode']!r} must be {exp['req_mode']!r}")
    if ip["resolved_mode_readback"] != exp["req_mode"]:
        _die(f"rep={r['rep']} arm={arm}: resolved_mode_readback "
             f"{ip['resolved_mode_readback']!r} must equal requested {exp['req_mode']!r}")
    if ip["saved_budget_bytes"] != exp["saved"] \
            or ip["effective_budget_bytes"] != exp["effective"]:
        _die(f"rep={r['rep']} arm={arm}: saved/effective budget "
             f"({ip['saved_budget_bytes']!r}/{ip['effective_budget_bytes']!r}) "
             f"must both be ({exp['saved']!r}/{exp['effective']!r})")
    if ip["headroom_bytes"] != exp["headroom"]:
        _die(f"rep={r['rep']} arm={arm}: headroom_bytes {ip['headroom_bytes']!r} "
             f"must be {exp['headroom']!r}")
    if (ip["decay_interval_ms"], ip["decay_rate_bp"], ip["reuse_factor"]) != \
            (exp["decay_interval_ms"], exp["decay_rate_bp"], exp["reuse_factor"]):
        _die(f"rep={r['rep']} arm={arm}: resolved decay/reuse "
             f"{(ip['decay_interval_ms'], ip['decay_rate_bp'], ip['reuse_factor'])!r} "
             f"must be {(exp['decay_interval_ms'], exp['decay_rate_bp'], exp['reuse_factor'])!r}")
    if ip["post_pause_op_bytes"] != POST_PAUSE_BYTES:
        _die(f"rep={r['rep']} arm={arm}: post_pause_op_bytes must be {POST_PAUSE_BYTES}")
    for k in ("dense_phase_ns", "post_pause_op_ns", "pause_actual_ns"):
        if not _u64(ip[k]):
            _die(f"rep={r['rep']} arm={arm}: idle_protocol.{k} must be a nonnegative integer")
    # Root ops/checksum describe ONLY the dense phase (judge restores them).
    if ip["dense_ops"] != r["ops"]:
        _die(f"rep={r['rep']} arm={arm}: dense_ops {ip['dense_ops']} != root ops {r['ops']}")
    if ip["dense_checksum"] != r["checksum"]:
        _die(f"rep={r['rep']} arm={arm}: dense_checksum != root checksum")
    nopause = scenario == "large_dense_idle1_nopause"
    want_pause = 0 if nopause else PAUSE_MS
    if ip["pause_requested_ms"] != want_pause:
        _die(f"rep={r['rep']} arm={arm}: pause_requested_ms must be {want_pause}")
    if nopause and ip["pause_actual_ns"] != 0:
        _die(f"rep={r['rep']} arm={arm}: no-pause control must report pause_actual_ns 0")
    if not nopause and ip["pause_actual_ns"] <= 0:
        _die(f"rep={r['rep']} arm={arm}: pause_actual_ns must be positive")
    for k in ("cache_usable_bytes", "total_slots", "rss_bytes", "peak_rss_bytes"):
        if not _num3(ip[k]):
            _die(f"rep={r['rep']} arm={arm}: idle_protocol.{k} must be a 3-array of numbers/null")
    if not _u64(ip["headroom_bytes"]) or not _u64(ip["decay_interval_ms"]) \
            or not _u64(ip["decay_rate_bp"]) or not _u64(ip["reuse_factor"]):
        _die(f"rep={r['rep']} arm={arm}: gauge config fields must be nonnegative integers")
    if arm == "mi":
        # No sefer heap: cache gauge fields null/zero (oracle zero).
        if ip["cache_usable_bytes"] != [None, None, None]:
            _die(f"rep={r['rep']} arm=mi: cache_usable_bytes must be all null")
        if ip["resolved_mode_readback"] is not None:
            _die(f"rep={r['rep']} arm=mi: resolved_mode_readback must be null")
        if ip["saved_budget_bytes"] is not None or ip["effective_budget_bytes"] is not None:
            _die(f"rep={r['rep']} arm=mi: budget fields must be null")
    if not isinstance(ip["release_oracle"], dict):
        _die(f"rep={r['rep']} arm={arm}: missing release_oracle object")
    ro = ip["release_oracle"]
    for k in ORACLE_KEYS:
        if k not in ro:
            _die(f"rep={r['rep']} arm={arm}: release_oracle missing key {k}")
    if ro["encoding_version"] != 2:
        _die(f"rep={r['rep']} arm={arm}: encoding_version must be 2")
    if not _num3(ro["checkpoint_boundaries"]):
        _die(f"rep={r['rep']} arm={arm}: checkpoint_boundaries must be a 3-array")
    if not _u64(ro["capture_boundary"]) or ro["capture_boundary"] < ro["checkpoint_boundaries"][2]:
        _die(f"rep={r['rep']} arm={arm}: capture_boundary must be >= checkpoint 3 boundary")
    for k in ORACLE_KEYS:
        if k.endswith(("_delta", "_events", "_confirmed", "_unknown", "boundary")):
            if k in ("checkpoint_boundaries", "capture_boundary"):
                continue
            if not _u64(ro[k]):
                _die(f"rep={r['rep']} arm={arm}: release_oracle.{k} must be a nonnegative integer")
    if not isinstance(ro["idle_mapping_lengths"], list) \
            or not isinstance(ro["idle_release_usable"], list) \
            or not isinstance(ro["idle_release_usable_single_op_window"], list):
        _die(f"rep={r['rep']} arm={arm}: idle mapping/usable must be arrays")
    # Population distinction: `idle_release_usable` (whole-run attempted
    # events) and `idle_release_usable_single_op_window` (only records with
    # capture index in [b2, b3)) are DIFFERENT populations; their totals must
    # be internally consistent (window total <= whole-run total).
    if not _u64(ro["idle_release_usable_whole_run_total"]):
        _die(f"rep={r['rep']} arm={arm}: idle_release_usable_whole_run_total must be a nonnegative integer")
    if not _u64(ro["idle_release_usable_single_op_window_total"]):
        _die(f"rep={r['rep']} arm={arm}: idle_release_usable_single_op_window_total must be a nonnegative integer")
    if ro["idle_release_usable_single_op_window_total"] > ro["idle_release_usable_whole_run_total"]:
        _die(f"rep={r['rep']} arm={arm}: op-window usable total exceeds whole-run usable total")
    if len(ro["idle_release_usable_single_op_window"]) != ro["idle_events_single_op_window"]:
        _die(f"rep={r['rep']} arm={arm}: op-window usable list length != idle_events_single_op_window")
    # Policy: at most ONE idle release span per qualifying owner event in the
    # single-op window (the window brackets a single operation; a second
    # span for the same owner event is a protocol violation).
    if ro["idle_events_single_op_window"] > 1:
        _die(f"rep={r['rep']} arm={arm}: idle_events_single_op_window "
             f"{ro['idle_events_single_op_window']} > 1 (at most one release "
             f"span per qualifying owner event)")
    # Policy: at most ONE CONFIRMED release in the single-op window. Per the
    # capture schema (`EventRecord::confirmed_release` is a per-event boolean
    # flag; each release attempt yields at most one captured RELEASED event,
    # see idle_diag.rs) this must be <= the attempted window count, hence <= 1;
    # two confirmations behind one attempt are a protocol violation.
    if ro["idle_confirmed_single_op_window"] > 1:
        _die(f"rep={r['rep']} arm={arm}: idle_confirmed_single_op_window "
             f"{ro['idle_confirmed_single_op_window']} > 1 (at most one confirmed "
             f"release in the single-op window)")
    # Confirmations are a subset of the attempts of the same window.
    if ro["idle_confirmed_single_op_window"] > ro["idle_events_single_op_window"]:
        _die(f"rep={r['rep']} arm={arm}: idle_confirmed_single_op_window "
             f"{ro['idle_confirmed_single_op_window']} exceeds the attempted window count "
             f"{ro['idle_events_single_op_window']}")
    if len(ro["idle_release_usable"]) != ro["idle_tagged_events"]:
        _die(f"rep={r['rep']} arm={arm}: whole-run usable list length != idle_tagged_events")
    if sum(ro["idle_release_usable"]) != ro["idle_release_usable_whole_run_total"]:
        _die(f"rep={r['rep']} arm={arm}: whole-run usable total != sum(idle_release_usable)")
    if sum(ro["idle_release_usable_single_op_window"]) != ro["idle_release_usable_single_op_window_total"]:
        _die(f"rep={r['rep']} arm={arm}: op-window usable total != sum(idle_release_usable_single_op_window)")
    # Reconciliation and attribution (mirror of the judge's fail-closed oracle).
    if ro["idle_attempted_counter_delta"] != ro["idle_tagged_events"]:
        _die(f"rep={r['rep']} arm={arm}: attempted-counter delta != tagged idle events")
    if ro["interval_zero_conflicts_delta"] != 0:
        _die(f"rep={r['rep']} arm={arm}: nonzero idle x interval-zero conflict delta")
    if nopause:
        # No-pause control C: zero idle-cause releases over the WHOLE control
        # run (whole-run tagged count, matching the judge's fail-closed
        # oracle — not only the single-op window).
        if ro["idle_tagged_events"] != 0:
            _die(f"rep={r['rep']} arm={arm}: no-pause control must have 0 idle events over the WHOLE run")
    elif arm in ("sefer", "sefer_cache1g", "sefer_cache2g") or arm == "mi":
        # Lazy controls (control A + paired Lazy profile controls) and the
        # heap-less context arm: zero idle events over the whole run.
        if ro["idle_tagged_events"] != 0:
            _die(f"rep={r['rep']} arm={arm}: control/context arm must have zero idle events")
    else:  # treatment B
        if ro["idle_events_single_op_window"] < 1 or ro["idle_confirmed_single_op_window"] < 1:
            _die(f"rep={r['rep']} arm={arm}: treatment must have >=1 confirmed idle release in the single-op window")


def validate(raw_path, scenario, kind, reps):
    reps = int(reps)
    if kind == "idle":
        arms, scenarios, require_idle = IDLE_ARMS, IDLE_SCENARIOS, True
    elif kind == "baseline":
        arms, scenarios, require_idle = BASELINE_ARMS, BASELINE_SCENARIOS, False
    elif kind == "base":
        arms, scenarios, require_idle = None, None, False
    else:
        _die(f"unknown kind {kind!r}")
    if scenarios is not None and scenario not in scenarios:
        _die(f"unknown scenario {scenario!r} for kind {kind}")
    with open(raw_path, encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    by = {}
    found_arms = set()
    for r in recs:
        arm = validate_base(r, scenario, reps)
        has_idle = isinstance(r.get("idle_protocol"), dict)
        if require_idle and not has_idle:
            _die(f"rep={r['rep']} arm={arm}: idle scenario record missing idle_protocol")
        if has_idle:
            validate_idle_protocol(r, scenario)
        if (r["rep"], arm) in by:
            _die(f"duplicate record rep={r['rep']} arm={arm}")
        by[(r["rep"], arm)] = r
        found_arms.add(arm)
    if arms is None:  # "base" kind: grid read from the file
        arms = sorted(found_arms)
    for rep in range(1, reps + 1):
        for arm in arms:
            if (rep, arm) not in by:
                _die(f"missing record rep={rep} arm={arm}")
    if len(recs) != reps * len(arms):
        _die(f"expected exactly {reps * len(arms)} records, got {len(recs)}")
    print(f"validation ok: {len(recs)} records, kind={kind} scenario={scenario}, "
          f"arms={arms}, all reps present")


def _expect_rejected(fixdir, fname, token, label):
    try:
        validate(os.path.join(fixdir, fname), "large_dense_idle1", "idle", 10)
    except SystemExit as exc:
        if token in str(exc):
            print(f"selftest ok: invalid fixture ({label}) rejected")
            return
        raise
    _die(f"selftest: invalid fixture ({label}) was NOT rejected")


def selftest():
    """Validator self-test (docs/fixture mechanism, no inline tests):
    (1) the committed valid synthetic fixture must pass;
    (2) a synthetic fixture whose treatment record carries an op-window
        event count of 2 must be REJECTED by the max-one-release rule;
    (3) a synthetic fixture with ONE attempted op-window event but TWO
        confirmed op-window releases must be REJECTED by the max-one-
        confirmation rule.
    """
    fixdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture")
    validate(os.path.join(fixdir, "idle_synthetic.jsonl"), "large_dense_idle1", "idle", 10)
    _expect_rejected(fixdir, "idle_synthetic_invalid_window2.jsonl",
                     "at most one release span per qualifying owner event",
                     "idle_events_single_op_window=2")
    _expect_rejected(fixdir, "idle_synthetic_invalid_confirm2.jsonl",
                     "at most one confirmed release in the single-op window",
                     "idle_confirmed_single_op_window=2")
    print("selftest ok: valid fixture accepted; invalid fixtures rejected")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        validate(*sys.argv[1:])
