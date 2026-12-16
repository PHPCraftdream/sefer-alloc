#!/usr/bin/env python3
"""P601 strict manual-slot JSON validator and paired reducer (stdlib only).

P601 stacks the P429/P600 large-cache levers: the three new arms
(`sefer_cache2g`, `sefer_thp2_cache2g`, `sefer_thp2_cache2g_prefix`) request a
2 GiB large-cache budget/headroom, and the prefix arm additionally enables the
prefer-used-large-prefix phase. Common arms (`sefer`, `sefer_thp2`,
`sefer_stack_b`) reuse the exact P600 record schemas verbatim — the shared
validators are imported from `p600_slot_tools`, never copied.

The tool never executes the judge. Raw stdout JSON is normalized via collect
with only rep, slot_arm, and host injected; duplicate JSON keys/collisions,
duplicate rep/arm pairs, unknown identities, malformed status files, and any
schema/oracle disagreement fail closed BEFORE any judge/price output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import statistics
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), REPO]
import p600_slot_tools as p600  # noqa: E402
from p426_slot_tools import Fail, strict_json_loads  # noqa: E402
from p427_slot_tools import paired_stats, tcrit_975  # noqa: E402

ARMS = ("sefer", "sefer_control", "sefer_thp2", "sefer_cache2g",
        "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix", "sefer_stack_b", "mi")
SCENARIOS = p600.SCENARIOS
CLEAN_REPS, DIAG_REPS = 20, 5
GIB = 2 << 30
# THP2-enabled arms: exact 4-key P600 tuple {mode,min_bytes,budget_bytes,gradient}
# with min_bytes=2 MiB and budget_bytes=0 (the P600 judge's sefer_thp2/stack
# serialization; the new thp2_cache2g arms enable the SAME THP2 tuple).
THP_ARMS = {"sefer_thp2", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix", "sefer_stack_b"}
# Arms whose diagnostic records carry a large_cache_config readback.
CACHE_ARMS = {"sefer", "sefer_control", "sefer_cache2g", "sefer_thp2_cache2g",
              "sefer_thp2_cache2g_prefix", "sefer_stack_b"}
# Arms that REQUEST the fixed 2 GiB budget/headroom (P600 stack_b contract).
CACHE2G_ARMS = {"sefer_cache2g", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix", "sefer_stack_b"}
NEW_ARMS = {"sefer_cache2g", "sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix"}
# Arms whose diagnostics emit the `p601_cache_stack` root object (both new
# P601 labels plus the pre-existing `sefer_cache2g` budget arm; the Rust
# `p601_stack::is_p601_cache` set).
P601_CACHE_ARMS = {"sefer_cache2g", *NEW_ARMS}
STACK_ARMS = {"sefer_stack_b"}
TREATMENT_ARMS = tuple(a for a in ARMS if a not in {"sefer", "sefer_control", "mi"})
# P429 lever readback per arm (prefault_fresh_large, prefer_used_large_prefix),
# grounded in the P600 archived activations: baselines are explicitly
# false/false; stack_b keeps the P600 stack prefault; the prefix arm enables
# ONLY the prefix phase (it is not a stack arm, so no prefault).
P429_EXPECTED = {"sefer": (False, False), "sefer_control": (False, False),
                 "sefer_thp2": (False, False), "sefer_cache2g": (False, False),
                 "sefer_thp2_cache2g": (False, False),
                 "sefer_thp2_cache2g_prefix": (False, True),
                 "sefer_stack_b": (True, False)}
P429_KEYS = p600.P429_KEYS
P429_CONFIG_KEYS = p600.P429_CONFIG_KEYS
P429_COUNTER_KEYS = p600.P429_COUNTER_KEYS
THP_KEYS = p600.THP_KEYS
CACHE_KEYS = {"raw_requested_budget_bytes", "raw_requested_headroom_bytes",
              "expected_decay_rate_bp", "expected_decay_interval_ms",
              "fixed_reuse_factor", "saved_budget_bytes", "effective_budget_bytes",
              "resolved_headroom_bytes", "resolved_decay_rate_bp",
              "resolved_decay_interval_ms", "resolved_reuse_factor", "slots",
              "cached_used_bytes", "config_conflicts_delta"}
need, integer, number, exact = p600.need, p600.integer, p600.number, p600.exact
# Exact key set of the P601 `p601_cache_stack` root object (diagnostic build;
# the clean build carries ONLY the three config keys).
P601_STACK_KEYS = {"requested", "publication", "resolved",
                  "p381_large_cache_hits_delta", "sefer_large_cache_used_post",
                  "p481_deltas"}
P601_STACK_CFG = {"prefault_fresh_large", "prefer_used_large_prefix"}


def validate_p601_stack(obj, arm, what, diag):
    """Strict exact-key validation of the `p601_cache_stack` root object for
    the three P601 cache arms. Config halves validate against P429_EXPECTED
    (requested == publication == resolved); diagnostic halves carry the root
    P381 hits delta, the sefer large-cache used gauge and the six P481
    deltas with conflict == 0, prefault counters == 0 for every P601 arm,
    and the prefix phase oracle (prefix arm: hits == P481 prefix slot and
    strictly positive hits/deviations; other arms: both prefix slots zero)."""
    need(isinstance(obj, dict), f"{what}: missing p601_cache_stack")
    keys = P601_STACK_KEYS if diag else {"requested", "publication", "resolved"}
    exact(obj, keys, f"{what}.p601_cache_stack")
    for k in ("requested", "publication", "resolved"):
        exact(obj[k], P601_STACK_CFG, f"{what}.p601_cache_stack.{k}")
    pf, px = P429_EXPECTED[arm]
    want = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
    need(obj["requested"] == obj["publication"] == obj["resolved"] == want,
         f"{what}: P601 cache request/publication/resolution mismatch")
    if diag:
        hits = integer(obj["p381_large_cache_hits_delta"], f"{what}.p601_cache_stack.p381_large_cache_hits_delta")
        integer(obj["sefer_large_cache_used_post"], f"{what}.p601_cache_stack.sefer_large_cache_used_post")
        ds = obj["p481_deltas"]
        need(isinstance(ds, list) and len(ds) == 6, f"{what}: P601 P481 deltas must be six entries")
        for v in ds:
            integer(v, f"{what}.p601_cache_stack.p481_deltas")
        need(ds[5] == 0, f"{what}: P601 P481 conflict delta nonzero")
        # No P601 cache arm enables the prefault lever: prefault slots must be zero.
        need(ds[0] == ds[1] == ds[2] == 0, f"{what}: P601 prefault counters unexpectedly active")
        if px:
            # Root P381 counter is monotone (integer() enforces >= 0 = no decrease)
            # and must mirror the P481 prefix slot; a live prefix phase has
            # strictly positive hits AND deviations.
            need(ds[3] == hits and hits > 0 and ds[4] > 0,
                 f"{what}: P601 prefix activation invalid (hits/prefix/deviations)")
        else:
            need(ds[3] == ds[4] == 0, f"{what}: P601 prefix counters unexpectedly active")
    return obj


def expected_thp():
    """P601 THP2 tuple: identical for every THP-enabled arm (2 MiB gradient)."""
    return p600.expected_thp("sefer_thp2")


def validate_thp(rec, arm, what):
    thp = rec.get("thp_config")
    need(thp is not None, f"{what}: missing thp_config")
    exact(thp, THP_KEYS, f"{what}.thp_config")
    for name in ("requested", "resolved", "process"):
        need(isinstance(thp[name], dict), f"{what}.thp_config.{name}: expected object")
    for k in ("config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta"):
        integer(thp[k], f"{what}.thp_config.{k}")
    need(thp["config_conflicts_delta"] == thp["tuple_conflicts_delta"] == 0, f"{what}: THP config conflict")
    want = expected_thp()
    need(thp["requested"] == thp["resolved"] == thp["process"] == want, f"{what}: THP request mismatch")
    return thp


def validate_p429(act, arm, what, root_hits=None):
    exact(act, P429_KEYS, f"{what}.p429_activation")
    if arm == "mi":
        need(act["applicable"] is False, f"{what}: mi P429 must be n/a")
        for k in P429_KEYS - {"applicable"}:
            need(act[k] is None, f"{what}: mi {k} must be null")
        return act
    need(act["applicable"] is True, f"{what}: P429 not applicable")
    for key in ("requested", "publication", "resolved"):
        exact(act[key], P429_CONFIG_KEYS, f"{what}.p429.{key}")
    pf, px = P429_EXPECTED[arm]
    want = dict(zip(("prefault_fresh_large", "prefer_used_large_prefix"), (pf, px)))
    need(act["requested"] == act["publication"] == act["resolved"] == want,
         f"{what}: P429 request/publication/resolution mismatch")
    integer(act["config_conflicts_delta"], f"{what}.p429 conflict")
    need(act["config_conflicts_delta"] == 0, f"{what}: P429 config conflict")
    need(isinstance(act["supported_kernel"], bool), f"{what}: supported_kernel must be bool")
    exact(act["counters"], P429_COUNTER_KEYS, f"{what}.p429 counters")
    for k, v in act["counters"].items():
        integer(v, f"{what}.p429.{k}")
    # Empirical (archived P600): independent_p381_large_cache_hits_delta is a
    # process-wide gauge — it is 3819 even for sefer_thp2 whose ROOT
    # p381_large_cache_hits_delta is 0 — so it must NOT be equated with the
    # root delta (P600 validates it only as a non-negative integer).
    independent = integer(act["independent_p381_large_cache_hits_delta"], f"{what}.p429 independent hits")
    c = act["counters"]
    if pf:
        need(act["supported_kernel"], f"{what}: prefault arm needs supported kernel")
        need(c["prefault_eligible_calls"] > 0 and c["prefault_kernel_accepted"] == c["prefault_eligible_calls"]
             and c["prefault_refusals"] == 0, f"{what}: prefault activation oracle failed")
    else:
        need((c["prefault_eligible_calls"], c["prefault_kernel_accepted"], c["prefault_refusals"]) == (0, 0, 0),
             f"{what}: OFF prefault counters nonzero")
    if px:
        need(c["prefix_hits"] > 0 and c["prefix_deviations"] > 0 and c["prefix_deviations"] <= c["prefix_hits"],
             f"{what}: prefix activation oracle failed")
        need(act["independent_p381_large_cache_hits_delta"] == c["prefix_hits"],
             f"{what}: independent P381 confirmation failed for prefix")
    else:
        need(c["prefix_hits"] == c["prefix_deviations"] == 0, f"{what}: OFF prefix counters nonzero")
    return act


def validate_cache(cfg, arm, what):
    exact(cfg, CACHE_KEYS, f"{what}.large_cache_config")
    for k in CACHE_KEYS - {"slots"}:
        if cfg[k] is not None:
            integer(cfg[k], f"{what}.large_cache_config.{k}")
    exact(cfg["slots"], {"active_extension", "total"}, f"{what}.large_cache_config.slots")
    for v in cfg["slots"].values():
        if v is not None:
            integer(v, f"{what}.large_cache_config.slots")
    need(cfg["config_conflicts_delta"] == 0, f"{what}: cache config conflict")
    if arm in {"sefer", "sefer_control", "sefer_stack_b"}:
        p600.validate_cache(cfg, arm, what)  # exact P600 contract for the shared arms
    if arm in CACHE2G_ARMS:
        need(cfg["raw_requested_budget_bytes"] == GIB and cfg["raw_requested_headroom_bytes"] == GIB,
             f"{what}: 2 GiB cache budget/headroom request mismatch")
        need(cfg["saved_budget_bytes"] == cfg["effective_budget_bytes"] == cfg["resolved_headroom_bytes"] == GIB,
             f"{what}: 2 GiB cache resolved budget/headroom mismatch")
    return cfg


def validate_windows(rec, scenario, what):
    windows = rec.get("p429_windows")
    exact(windows, {"alloc", "write", "free"}, f"{what}.p429_windows")
    for phase in ("alloc", "write", "free"):
        exact(windows[phase], {"ns", "count", "bytes"}, f"{what}.p429_windows.{phase}")
        for k, v in windows[phase].items():
            integer(v, f"{what}.p429_windows.{phase}.{k}")
    need(windows["alloc"]["count"] == windows["free"]["count"]
         and windows["alloc"]["bytes"] == windows["free"]["bytes"], f"{what}: P429 alloc/free mismatch")
    need(windows["write"]["bytes"] == windows["write"]["count"], f"{what}: P429 write count/bytes mismatch")
    if scenario == "large_dense":
        need(windows["write"]["count"] > 0, f"{what}: dense write window empty")
    else:
        need(windows["write"] == {"ns": 0, "count": 0, "bytes": 0}, f"{what}: large write window must be zero")


def validate_diag(rec, arm, what, scenario):
    p429_active = scenario in {"large", "large_dense"}
    if p429_active:
        act = rec.get("p429_activation")
        need(act is not None, f"{what}: missing p429_activation")
        hits = integer(rec.get("p381_large_cache_hits_delta"), f"{what}.p381_large_cache_hits_delta")
        validate_p429(act, arm, what, hits)
        validate_windows(rec, scenario, what)
    else:
        need("p429_activation" not in rec and "p429_windows" not in rec,
             f"{what}: unexpected P429 fields outside large scenarios")
    if arm in STACK_ARMS:
        p600.validate_stack(rec.get("p600_stack"), arm, what, True)
    elif "p600_stack" in rec:
        raise Fail(f"{what}: unexpected p600_stack")
    if arm in P601_CACHE_ARMS:
        validate_p601_stack(rec.get("p601_cache_stack"), arm, what, True)
    elif "p601_cache_stack" in rec:
        raise Fail(f"{what}: unexpected p601_cache_stack")
    if arm in CACHE_ARMS:
        validate_cache(rec.get("large_cache_config"), arm, what)
    else:
        need("large_cache_config" not in rec, f"{what}: unexpected large_cache_config")
    hits = integer(rec.get("p381_large_cache_hits_delta"), f"{what}.p381_large_cache_hits_delta")
    used_post = rec.get("sefer_large_cache_used_post")
    if arm in CACHE_ARMS:
        integer(used_post, f"{what}.sefer_large_cache_used_post")
        # Scenario-aware cache-hit oracle. In the real archived P600 records the
        # `sefer` arm shows positive P381 hits in large_dense (3819), large
        # (3819) and wild (4608) but the phase scenario is prefix-phase driven
        # and cache activity is not contractually guaranteed (archived phase
        # shows 1983, tolerated at zero). So hits must be strictly positive in
        # large/large_dense/wild and merely non-negative in phase.
        if scenario != "phase":
            need(hits > 0, f"{what}: cache-config arm needs positive P381 hits in {scenario}")
    else:
        need(used_post is None, f"{what}: {arm} sefer_large_cache_used_post must be null")
        need(hits == 0, f"{what}: {arm} has no large cache; P381 hits must be zero")
    advice = integer(rec.get("thp_advised_bytes_delta"), f"{what}.thp_advised_bytes_delta")
    if arm in THP_ARMS:
        thp = validate_thp(rec, arm, what)
        need(advice == thp["advised_bytes_delta"], f"{what}: THP advice delta mismatch")
    elif "thp_config" in rec:
        raise Fail(f"{what}: unexpected thp_config")
    if scenario == "phase":
        need(advice == 0, f"{what}: phase THP advice must be zero for all arms")
    elif arm in THP_ARMS:
        need(advice > 0, f"{what}: {arm} needs positive THP advice in {scenario}")
    if arm in STACK_ARMS:
        stack = rec["p600_stack"]
        need(stack["p381_large_cache_hits_delta"] == rec["p381_large_cache_hits_delta"], f"{what}: P600/root P381 mismatch")
        need(stack["sefer_large_cache_used_post"] == rec["sefer_large_cache_used_post"], f"{what}: P600/root used gauge mismatch")
    if arm in P601_CACHE_ARMS:
        stack = rec["p601_cache_stack"]
        need(stack["p381_large_cache_hits_delta"] == rec["p381_large_cache_hits_delta"], f"{what}: P601/root P381 mismatch")
        need(stack["sefer_large_cache_used_post"] == rec["sefer_large_cache_used_post"], f"{what}: P601/root used gauge mismatch")


def retention_status(diag, scenario):
    """P600-style retention accounting oracle, adapted to the P601 stacks:
    ACTIVE iff the arm's diagnostic `sefer_large_cache_used_post` STRICTLY
    exceeds the same repetition's baseline `sefer`
    `large_cache_config.resolved_headroom_bytes`, else UNKNOWN (equality is
    not ACTIVE; this is byte accounting only, never physical residency, and
    UNKNOWN is never a hard fail). Baseline/gauge schema is already strictly
    validated by `validate_diag`, so here a missing structure fails closed."""
    retention = {}
    for rep in range(1, DIAG_REPS + 1):
        base_cfg = diag[rep, "sefer"].get("large_cache_config")
        need(isinstance(base_cfg, dict) and "resolved_headroom_bytes" in base_cfg,
             f"{scenario} rep{rep}: retention baseline schema missing")
        base_headroom = base_cfg["resolved_headroom_bytes"]
        for arm in sorted(P601_CACHE_ARMS | STACK_ARMS):
            root = "p600_stack" if arm in STACK_ARMS else "p601_cache_stack"
            stack_obj = diag[rep, arm].get(root)
            need(isinstance(stack_obj, dict) and "sefer_large_cache_used_post" in stack_obj,
                 f"{scenario} rep{rep} {arm}: retention gauge schema missing ({root})")
            used_post = stack_obj["sefer_large_cache_used_post"]
            retention[rep, arm] = ("ACTIVE" if used_post > base_headroom
                                   else "UNKNOWN: used_post <= default headroom")
    return retention


def validate_clean(rec, arm, what):
    for k in ("p429_activation", "p429_windows", "large_cache_config",
              "p381_large_cache_hits_delta", "sefer_large_cache_used_post",
              "thp_advised_bytes_delta"):
        need(k not in rec, f"{what}: diag-only field {k} in clean")
    number(rec.get("ns_per_op"), f"{what}.ns_per_op", True)
    integer(rec.get("peak_rss"), f"{what}.peak_rss", 1)
    if arm in THP_ARMS:
        validate_thp(rec, arm, what)
    elif "thp_config" in rec:
        raise Fail(f"{what}: unexpected thp_config")
    if arm in STACK_ARMS:
        p600.validate_stack(rec.get("p600_stack"), arm, what, False)
    elif "p600_stack" in rec:
        raise Fail(f"{what}: unexpected p600_stack")
    if arm in P601_CACHE_ARMS:
        validate_p601_stack(rec.get("p601_cache_stack"), arm, what, False)
    elif "p601_cache_stack" in rec:
        raise Fail(f"{what}: unexpected p601_cache_stack")


def order_for(rep):
    shift = ((rep - 1) // 2) % len(ARMS)
    shifted = ARMS[shift:] + ARMS[:shift]
    return tuple(reversed(shifted)) if rep % 2 == 0 else shifted


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [strict_json_loads(line, f"{path}:{i}") for i, line in enumerate(f, 1) if line.strip()]


def check_series(rows, scenario, reps, clean, host):
    need(len(rows) == reps * len(ARMS), f"{scenario}: wrong record count")
    by = {}
    seq = {r: [] for r in range(1, reps + 1)}
    identity = {}
    for i, row in enumerate(rows):
        w = f"{scenario} row {i}"
        need(isinstance(row, dict), f"{w}: not object")
        rep, label = row.get("rep"), row.get("slot_arm")
        need(isinstance(rep, int) and not isinstance(rep, bool) and 1 <= rep <= reps, f"{w}: invalid rep")
        need(label in ARMS, f"{w}: unknown label")
        need((rep, label) not in by, f"{w}: duplicate rep/arm")
        by[rep, label] = row
        seq[rep].append(label)
        need(row.get("host") == host and row.get("scenario") == scenario, f"{w}: host/scenario mismatch")
        need(row.get("arm") == ("sefer" if label == "sefer_control" else label), f"{w}: arm identity mismatch")
        for k in ("seed", "scale", "ops", "checksum"):
            need(k in row and row[k] is not None, f"{w}: missing {k}")
        ident = tuple(row[k] for k in ("seed", "scale", "ops", "checksum"))
        if rep in identity:
            need(ident == identity[rep], f"{w}: workload identity mismatch")
        identity[rep] = ident
        if clean:
            validate_clean(row, label, w)
        else:
            validate_diag(row, label, w, scenario)
    for r in range(1, reps + 1):
        need(tuple(seq[r]) == order_for(r), f"{scenario}: ABBA order mismatch at rep {r}")
    need(set(by) == {(r, a) for r in range(1, reps + 1) for a in ARMS}, f"{scenario}: incomplete matrix")
    return by


def stats(nums, dens, label):
    need(len(nums) == len(dens) == CLEAN_REPS, f"{label}: exactly 20 pairs required")
    for i, (n, d) in enumerate(zip(nums, dens), 1):
        number(n, f"{label} numerator {i}", True)
        number(d, f"{label} denominator {i}", True)
    out = paired_stats(nums, dens, label)
    need(len(out["ratios"]) == CLEAN_REPS and all(math.isfinite(x) and x > 0 for x in out["ratios"]),
         f"{label}: invalid ratio arithmetic")
    need(math.isfinite(out["ci_lo"]) and math.isfinite(out["ci_hi"]) and out["ci_lo"] <= out["ci_hi"],
         f"{label}: invalid CI")
    return out


def additivity(sefer, thp2, cache2g, combo):
    logs = []
    for i, vals in enumerate(zip(combo, thp2, cache2g, sefer), 1):
        a, b, c, d = [number(v, f"additivity rep{i}", True) for v in vals]
        x = math.log(a) - math.log(b) - math.log(c) + math.log(d)
        need(math.isfinite(x), f"additivity rep{i}: invalid log contrast")
        logs.append(x)
    mean = statistics.fmean(logs)
    half = tcrit_975(19) * statistics.stdev(logs) / math.sqrt(20)
    lo, hi = mean - half, mean + half
    need(all(math.isfinite(x) for x in (mean, lo, hi)) and lo <= hi, "additivity CI arithmetic invalid")
    return logs, mean, lo, hi


def reduce(clean_path, diag_path, scenario, host_path):
    need(scenario in SCENARIOS, "invalid scenario")
    host = open(host_path, encoding="utf-8").read().strip()
    need(bool(host), "empty host identity")
    clean = check_series(load_jsonl(clean_path), scenario, CLEAN_REPS, True, host)
    diag = check_series(load_jsonl(diag_path), scenario, DIAG_REPS, False, host)
    for rep in range(1, DIAG_REPS + 1):
        for arm in ARMS:
            keys = ("seed", "scale", "ops", "checksum")
            need(tuple(clean[rep, arm][k] for k in keys) == tuple(diag[rep, arm][k] for k in keys),
                 f"rep {rep} {arm}: clean/diag workload identity mismatch")
    # All validation and oracles above fail closed BEFORE any judge/price JSON.
    times = {a: [clean[r, a]["ns_per_op"] for r in range(1, 21)] for a in ARMS}
    print(f"scenario={scenario} host={host}; clean=20, diag=5; diagnostic wall time NOT USED")
    retention = retention_status(diag, scenario)
    print("mechanism[cache retention]: " + json.dumps(
        {f"rep{rep}/{arm}": value for (rep, arm), value in retention.items()}, sort_keys=True))
    act_summary = {}
    for arm in ARMS:
        if arm == "mi":
            act_summary[arm] = "not_applicable"
            continue
        pf, px = P429_EXPECTED[arm]
        act_summary[arm] = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px,
                            "cache2g_request": arm in CACHE2G_ARMS, "thp2": arm in THP_ARMS}
    print("activation oracles: " + json.dumps(act_summary, sort_keys=True))
    scontrol = stats(times["sefer_control"], times["sefer"], "sefer_control/sefer")
    control_ok = scontrol["ci_lo"] >= .98 and scontrol["ci_hi"] <= 1.02
    # Gate ALL treatment-time PASS/NO conclusions on the control anchor: if the
    # sefer_control CI leaves [0.98,1.02], the timing instrument is suspect and
    # every verdict becomes UNKNOWN (estimate intervals are still printed).
    timing_verdicts = control_ok
    print(f"control CI=[{scontrol['ci_lo']:.6f},{scontrol['ci_hi']:.6f}] in [0.98,1.02]: "
          f"{'PASS' if control_ok else 'timing UNKNOWN'}")
    if scenario == "large_dense":
        for arm in TREATMENT_ARMS:
            parity = stats(times[arm], times["mi"], f"{arm}/mi")
            win = stats(times[arm], times["sefer"], f"{arm}/sefer")
            print(f"dense {arm} vs mi parity upper<=1.10: "
                  f"{'PASS' if timing_verdicts and parity['ci_hi'] <= 1.10 else ('UNKNOWN' if not timing_verdicts else 'NO')} "
                  f"CI=[{parity['ci_lo']:.6f},{parity['ci_hi']:.6f}]")
            print(f"dense {arm} vs sefer >=5% win upper<=0.95: "
                  f"{'PASS' if timing_verdicts and win['ci_hi'] <= .95 else ('UNKNOWN' if not timing_verdicts else 'NO')} "
                  f"CI=[{win['ci_lo']:.6f},{win['ci_hi']:.6f}]")
    if scenario in {"large", "wild", "phase"}:
        for arm in TREATMENT_ARMS:
            guard = stats(times[arm], times["sefer"], f"guard {arm}/sefer")
            verdict = ("within guard" if guard["ci_hi"] <= 1.00 else "price, remains flag") \
                if timing_verdicts else "UNKNOWN"
            print(f"{scenario} {arm}/sefer upper<=1.00: {verdict} CI=[{guard['ci_lo']:.6f},{guard['ci_hi']:.6f}]")
    for arm in ARMS:
        med = statistics.median([clean[r, arm]["peak_rss"] for r in range(1, 21)])
        mi = statistics.median([clean[r, "mi"]["peak_rss"] for r in range(1, 21)])
        ratio, delta = med / mi, med - mi
        breached = ratio > 1.10 and delta > 64 * 1024 * 1024
        print(f"memory {arm}/mi median peak_rss: ratio={ratio:.6f}, delta_bytes={delta}, breach={breached}")
    logs, mean, lo, hi = additivity(times["sefer"], times["sefer_thp2"], times["sefer_cache2g"],
                                    times["sefer_thp2_cache2g"])
    print(f"additivity log(thp2_cache2g)-log(thp2)-log(cache2g)+log(sefer): "
          f"contrasts={logs} mean={mean:.9g} 95% CI=[{lo:.9g},{hi:.9g}]")
    for arm in ARMS:
        print(f"mechanism[{arm}]: {json.dumps([diag[r, arm] for r in range(1, 6)], sort_keys=True)}")
    print("RESULT UNDER FLAG; no default change")


def collect(scenario, out):
    need(scenario in SCENARIOS, "invalid scenario")
    host = open(os.path.join(out, "host.txt"), encoding="utf-8").read().strip()
    need(bool(host), "empty host identity")
    collected = {"clean": [], "diag": []}
    for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        journal = os.path.join(out, series + "_order.txt")
        expected = []
        with open(journal, encoding="utf-8") as f:
            lines = f.read().splitlines()
        need(len(lines) == reps, f"{series}: journal repeat count mismatch")
        for rep, line in enumerate(lines, 1):
            fields = line.split()
            need(len(fields) == len(ARMS) + 1 and fields[0] == str(rep), f"{series}: malformed journal line {rep}")
            need(tuple(fields[1:]) == order_for(rep), f"{series}: ABBA order mismatch at rep {rep}")
            expected.extend((rep, arm) for arm in order_for(rep))
        wanted = {f"{series}_{scenario}_{arm}_rep{rep}.stdout" for rep, arm in expected}
        wanted_status = {f"{series}_{scenario}_{arm}_rep{rep}.status" for rep, arm in expected}
        found = {n for n in os.listdir(out) if n.startswith(series + "_") and n.endswith(".stdout")}
        need(found == wanted, f"{series}: output file set mismatch; missing={sorted(wanted - found)} extra={sorted(found - wanted)}")
        found_status = {n for n in os.listdir(out) if n.startswith(series + "_") and n.endswith(".status")}
        need(found_status == wanted_status,
             f"{series}: status file set mismatch; missing={sorted(wanted_status - found_status)} extra={sorted(found_status - wanted_status)}")
        for rep, arm in expected:
            path = os.path.join(out, f"{series}_{scenario}_{arm}_rep{rep}.stdout")
            status_path = os.path.join(out, f"{series}_{scenario}_{arm}_rep{rep}.status")
            status_lines = [l for l in open(status_path, encoding="utf-8").read().splitlines() if l.strip()]
            need(len(status_lines) == 1, f"{status_path}: expected exactly one non-empty status line")
            fields = status_lines[0].split()
            need(len(fields) == 1, f"{status_path}: expected a single token")
            try:
                rc = int(fields[0], 10)
            except ValueError:
                raise Fail(f"{status_path}: return code must be a single integer")
            need(rc == 0, f"{status_path}: nonzero return code {rc}")
            text = open(path, encoding="utf-8").read()
            json_lines = [l for l in text.splitlines() if l.lstrip().startswith("{")]
            need(len(json_lines) == 1, f"{path}: expected exactly one JSON line")
            row = p600.inject_record(json_lines[0], rep, arm, host, path)
            need(row.get("scenario") == scenario, f"{path}: scenario mismatch")
            need(row.get("arm") == ("sefer" if arm == "sefer_control" else arm), f"{path}: arm mismatch")
            collected[series].append(row)
    for series in ("clean", "diag"):
        with open(os.path.join(out, series + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in collected[series]:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")


def synthetic_record(scenario, label, seed, diag):
    """Single shared fixture model: selftest AND the offline fake judge both
    build records from this function, so the emulator cannot drift."""
    arm = "sefer" if label == "sefer_control" else label
    r = {"scenario": scenario, "arm": arm, "seed": seed, "scale": 1, "ops": 1000,
         "checksum": f"ck{seed}", "ns_per_op": 1000.0 + seed, "peak_rss": 200000000 + seed}
    if label in THP_ARMS:
        q = expected_thp()
        advice = 0 if scenario == "phase" else 12345
        r["thp_config"] = {"requested": dict(q), "resolved": dict(q), "process": dict(q),
                           "config_conflicts_delta": 0, "tuple_conflicts_delta": 0,
                           "advised_bytes_delta": advice, "charged_bytes_delta": 0}
    if label in STACK_ARMS:
        cfg = {"prefault_fresh_large": True, "prefer_used_large_prefix": False}
        r["p600_stack"] = {"requested": dict(cfg), "publication": dict(cfg), "resolved": dict(cfg)}
    if label in P601_CACHE_ARMS:
        pf, px = P429_EXPECTED[label]
        scfg = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
        r["p601_cache_stack"] = {"requested": dict(scfg), "publication": dict(scfg), "resolved": dict(scfg)}
    if not diag:
        return r
    hits = 42 if label in CACHE_ARMS else 0
    r.update(p381_large_cache_hits_delta=hits,
             # P601 cache arms sit exactly AT the baseline sefer default
             # headroom (256 MiB; equality -> retention UNKNOWN, the strict-
             # inequality boundary); stack_b is above it (-> ACTIVE).
             sefer_large_cache_used_post=(GIB + 1024 if label == "sefer_stack_b"
                                          else 256 << 20 if label in CACHE_ARMS else None),
             thp_advised_bytes_delta=0 if (scenario == "phase" or label not in THP_ARMS) else 12345)
    if label in CACHE_ARMS:
        raw = GIB if label in CACHE2G_ARMS else None
        r["large_cache_config"] = {"raw_requested_budget_bytes": raw, "raw_requested_headroom_bytes": raw,
                                   "expected_decay_rate_bp": 1000, "expected_decay_interval_ms": 1000,
                                   "fixed_reuse_factor": 2, "saved_budget_bytes": raw or (256 << 20),
                                   "effective_budget_bytes": raw, "resolved_headroom_bytes": raw or (256 << 20),
                                   "resolved_decay_rate_bp": 1000, "resolved_decay_interval_ms": 1000,
                                   "resolved_reuse_factor": 2, "slots": {"active_extension": 48, "total": 56},
                                   "cached_used_bytes": GIB, "config_conflicts_delta": 0}
    if label in STACK_ARMS:
        r["p600_stack"].update(p381_large_cache_hits_delta=hits,
                               sefer_large_cache_used_post=GIB + 1024,
                               p481_deltas=[7, 7, 0, 0, 0, 0])
    if label in P601_CACHE_ARMS:
        r["p601_cache_stack"].update(p381_large_cache_hits_delta=hits,
                                     sefer_large_cache_used_post=256 << 20,
                                     p481_deltas=[0, 0, 0, hits if P429_EXPECTED[label][1] else 0,
                                                  1 if P429_EXPECTED[label][1] else 0, 0])
    if scenario in {"large", "large_dense"}:
        if label == "mi":
            act = {"applicable": False, "requested": None, "publication": None, "resolved": None,
                   "independent_p381_large_cache_hits_delta": None, "config_conflicts_delta": None,
                   "counters": None, "supported_kernel": None}
        else:
            pf, px = P429_EXPECTED[label]
            c = {k: 0 for k in P429_COUNTER_KEYS}
            if pf:
                c.update(prefault_eligible_calls=7, prefault_kernel_accepted=7)
            if px:
                c.update(prefix_hits=hits, prefix_deviations=1)
            act = {"applicable": True, "requested": dict(zip(("prefault_fresh_large", "prefer_used_large_prefix"), (pf, px))),
                   "publication": dict(zip(("prefault_fresh_large", "prefer_used_large_prefix"), (pf, px))),
                   "resolved": dict(zip(("prefault_fresh_large", "prefer_used_large_prefix"), (pf, px))),
                   "independent_p381_large_cache_hits_delta": hits, "config_conflicts_delta": 0,
                   "counters": c, "supported_kernel": True}
        r["p429_activation"] = act
        write = {"ns": 200, "count": 5, "bytes": 5} if scenario == "large_dense" else {"ns": 0, "count": 0, "bytes": 0}
        r["p429_windows"] = {"alloc": {"ns": 100, "count": 10, "bytes": 4096}, "write": write,
                             "free": {"ns": 50, "count": 10, "bytes": 4096}}
    return r


def _write_fixtures(root, scenario):
    os.makedirs(root, exist_ok=True)
    paths = {}
    for name in ("host.txt",):
        paths[name] = os.path.join(root, name)
        open(paths[name], "w", encoding="utf-8", newline="\n").write("synthetic-host\n")
    for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        jp = os.path.join(root, series + "_order.txt")
        with open(jp, "w", encoding="utf-8", newline="\n") as f:
            for rep in range(1, reps + 1):
                f.write(f"{rep} " + " ".join(order_for(rep)) + "\n")
        for rep in range(1, reps + 1):
            for arm in order_for(rep):
                seed = 100 + rep
                rec = synthetic_record(scenario, arm, seed, series == "diag")
                # Raw stdout only: rep/slot_arm/host are injected by collect and
                # must NOT be present here (injected-key collision fails closed).
                need(not ({"rep", "slot_arm", "host"} & set(rec)), "fixture leaked injected keys")
                base = os.path.join(root, f"{series}_{scenario}_{arm}_rep{rep}")
                with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
                    f.write("RESULT fake_judge=true\n" + json.dumps(rec, separators=(",", ":")) + "\n")
                with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
                    f.write("0\n")
    return root


def selftest():
    need(order_for(1) == ARMS and order_for(2) == tuple(reversed(ARMS)), "ABBA order")
    # Full 20-repeat cyclic-shift/ABBA oracle: odd reps shift forward by
    # floor((rep-1)/2) mod 8, even reps reverse it. Across the 20 clean reps
    # each label occurs exactly 20 times overall, exactly 10 times in each half
    # (front four / back four slots), and at complementary positions within
    # each ABBA pair — not 10 times in every single slot position.
    need(len(ARMS) == 8, "arm count")
    label_total = {a: 0 for a in ARMS}
    label_half = {a: [0, 0] for a in ARMS}
    for r in range(1, CLEAN_REPS + 1):
        shift = ((r - 1) // 2) % len(ARMS)
        shifted = ARMS[shift:] + ARMS[:shift]
        want = tuple(reversed(shifted)) if r % 2 == 0 else shifted
        need(order_for(r) == want, f"ABBA cyclic order at rep {r}")
        for pos, label in enumerate(order_for(r)):
            label_total[label] += 1
            label_half[label][0 if pos < len(ARMS) // 2 else 1] += 1
    need(all(v == CLEAN_REPS for v in label_total.values()), "ABBA per-label total")
    # ABBA pairing: reps (2k-1, 2k) share a shift, and within each pair every
    # label sits at complementary slot positions p and (7-p) — exactly one in
    # the front half and one in the back half — so across the 10 pairs each
    # label occurs exactly 10 times in each half (each rep seats each label
    # exactly once, so the 10 per-half occurrences are guaranteed by
    # complementary positions in each ABBA pair, but they are not evenly
    # distributed among the four individual slots — the selftest does not
    # assert per-slot equality).
    need(all(half == CLEAN_REPS // 2 for halfs in label_half.values() for half in halfs),
         "ABBA per-half slot balance")
    for k in range(CLEAN_REPS // 2):
        odd, even = order_for(2 * k + 1), order_for(2 * k + 2)
        need(sorted(odd) == sorted(even) == sorted(ARMS), f"ABBA pair {k + 1}: perm mismatch")
        for label in ARMS:
            need(odd.index(label) + even.index(label) == len(ARMS) - 1,
                 f"ABBA pair {k + 1}: {label} positions not complementary")
    need(len(ARMS) == 8 and set(P429_EXPECTED) == set(ARMS) - {"mi"}, "arm tables")
    # Positive: full collect+reduce for every scenario on synthetic fixtures.
    with tempfile.TemporaryDirectory(prefix="p601-selftest-") as td:
        for scenario in SCENARIOS:
            out = _write_fixtures(os.path.join(td, scenario), scenario)
            collect(scenario, out)
            need(len(load_jsonl(os.path.join(out, "clean.jsonl"))) == CLEAN_REPS * len(ARMS), "clean collect")
            need(len(load_jsonl(os.path.join(out, "diag.jsonl"))) == DIAG_REPS * len(ARMS), "diag collect")
            # Keep the selftest stdout quiet: the full reduce transcript is
            # expected output, not a selftest signal; capture and assert on it.
            from contextlib import redirect_stdout
            from io import StringIO
            buf = StringIO()
            with redirect_stdout(buf):
                reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"), scenario,
                       os.path.join(out, "host.txt"))
            transcript = buf.getvalue()
            # Fixture statuses: P601 cache arms sit exactly AT the default
            # headroom (used_post == resolved_headroom_bytes) -> UNKNOWN;
            # stack_b sits above it -> ACTIVE.
            need(f'"rep1/sefer_cache2g": "UNKNOWN' in transcript and
                 f'"rep1/sefer_stack_b": "ACTIVE' in transcript,
                 "retention summary missing expected ACTIVE/UNKNOWN fixture statuses")
            # Verdict gating: dense parity/win lines are large_dense-only; guard
            # scenarios must carry guard verdict lines instead.
            dense_count = transcript.count("upper<=1.10") + transcript.count("upper<=0.95")
            guard_count = transcript.count("upper<=1.00")
            if scenario == "large_dense":
                need(dense_count == 2 * len(TREATMENT_ARMS) and guard_count == 0,
                     "large_dense: expected dense parity/win verdicts, no guard lines")
            else:
                need(guard_count == len(TREATMENT_ARMS) and dense_count == 0,
                     f"{scenario}: expected guard verdict lines, no dense parity/win verdicts")
    # Failed control anchor: a suspect sefer_control/sefer interval must force
    # every applicable timing verdict to UNKNOWN (never PASS/NO).
    with tempfile.TemporaryDirectory(prefix="p601-selftest-control-") as td:
        from contextlib import redirect_stdout
        from io import StringIO
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_control":
                r["ns_per_op"] = r["ns_per_op"] * 1.10
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"), "large_dense",
                   os.path.join(out, "host.txt"))
        broken = buf.getvalue()
        need("timing UNKNOWN" in broken, "broken control: control line must report timing UNKNOWN")
        verdict_lines = [l for l in broken.splitlines() if "upper<=1.10" in l or "upper<=0.95" in l]
        need(len(verdict_lines) == 2 * len(TREATMENT_ARMS), "broken control: dense verdict line count")
        need(all("UNKNOWN" in l for l in verdict_lines),
             "broken control: all dense verdicts must be UNKNOWN")
    # Retention boundary mutation: pin stack_b's gauge to EXACTLY the
    # baseline headroom (equality). The oracle must keep UNKNOWN (not ACTIVE)
    # and must never hard-fail on it.
    with tempfile.TemporaryDirectory(prefix="p601-selftest-bound-") as td:
        from contextlib import redirect_stdout
        from io import StringIO
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        headroom = next(r["large_cache_config"]["resolved_headroom_bytes"]
                        for r in rows if r["slot_arm"] == "sefer")
        for r in rows:
            if r["slot_arm"] == "sefer_stack_b":
                r["sefer_large_cache_used_post"] = headroom
                r["p600_stack"]["sefer_large_cache_used_post"] = headroom
        with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"), "large_dense",
                   os.path.join(out, "host.txt"))
        boundary = buf.getvalue()
        need('"rep1/sefer_stack_b": "UNKNOWN' in boundary
             and '"rep1/sefer_stack_b": "ACTIVE' not in boundary,
             "retention boundary: equality must stay UNKNOWN, not ACTIVE")
    # Negative boundary cases: each must fail closed before judge output.
    def expect_fail(scenario, mutate, what):
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory(prefix="p601-selftest-neg-") as td:
            out = _write_fixtures(os.path.join(td, scenario), scenario)
            collect(scenario, out)
            mutate(out, scenario)
            try:
                with redirect_stdout(StringIO()):
                    reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"), scenario,
                           os.path.join(out, "host.txt"))
            except (Fail, OSError):
                return
            raise Fail("negative accepted: " + what)

    def edit_diag(out, fn):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            fn(r)
        with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")

    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(slot_arm="sefer_thp2_cache2g", arm="sefer_thp2_cache2g")), "unknown/identity mismatch")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(p429_activation={**r["p429_activation"], "requested": {"prefault_fresh_large": True, "prefer_used_large_prefix": False}})), "P429 dense request mismatch")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(p429_activation={**r["p429_activation"], "config_conflicts_delta": 1})), "P429 conflict nonzero")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p429_activation"].__setitem__(
        "counters", {**r["p429_activation"]["counters"], "prefix_hits": 0})
        if r["slot_arm"] == "sefer_thp2_cache2g_prefix" else None), "prefix oracle zero hits")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p429_activation"].__setitem__("independent_p381_large_cache_hits_delta", -1) if "p429_activation" in r and r["slot_arm"] == "sefer" else None), "independent P381 negative delta")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(large_cache_config={**r["large_cache_config"], "raw_requested_budget_bytes": 1 << 30}) if r["slot_arm"] in CACHE2G_ARMS else None), "cache budget not 2 GiB")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(large_cache_config={**r["large_cache_config"], "resolved_headroom_bytes": (2 << 30) + 1}) if r["slot_arm"] in CACHE2G_ARMS else None), "cache headroom not 2 GiB")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(large_cache_config={**r["large_cache_config"], "config_conflicts_delta": 3}) if "large_cache_config" in r else None), "cache conflict nonzero")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(p381_large_cache_hits_delta=0) if r["slot_arm"] == "sefer_cache2g" else None), "cache arm zero hits")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(p381_large_cache_hits_delta=5) if r["slot_arm"] == "sefer_thp2" else None), "thp2-only arm nonzero hits")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(thp_advised_bytes_delta=0) if r["slot_arm"] == "sefer_thp2_cache2g" else None), "THP arm zero advice in dense")
    expect_fail("phase", lambda out, s: edit_diag(out, lambda r: r.update(thp_advised_bytes_delta=9) if r["slot_arm"] == "sefer_thp2" else None), "positive advice in phase")
    expect_fail("phase", lambda out, s: edit_diag(out, lambda r: r["thp_config"].__setitem__("advised_bytes_delta", 9) if r["slot_arm"] == "sefer_thp2" else None), "phase THP config advice nonzero")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(p600_stack={"requested": {}, "publication": {}, "resolved": {}}) if r["slot_arm"] == "sefer_thp2_cache2g" else None), "unexpected p600_stack on new arm")
    # P601 root-object mutants: mismatch, missing, wrong arm, oracle breaches.
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "requested", {"prefault_fresh_large": True, "prefer_used_large_prefix": False})
        if r["slot_arm"] == "sefer_thp2_cache2g" else None), "P601 cache request mismatch")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "publication", {"prefault_fresh_large": False, "prefer_used_large_prefix": False})
        if r["slot_arm"] == "sefer_thp2_cache2g_prefix" else None), "P601 prefix publication mismatch")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.pop("p601_cache_stack")
        if r["slot_arm"] == "sefer_cache2g" else None), "missing p601_cache_stack")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r.update(
        p601_cache_stack={"requested": {}, "publication": {}, "resolved": {}})
        if r["slot_arm"] == "sefer_thp2" else None), "p601_cache_stack on wrong arm")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "extra_diag", 1) if "p601_cache_stack" in r else None), "p601_cache_stack extra key")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "p481_deltas", [0, 0, 0, 0, 0, 1]) if "p601_cache_stack" in r else None), "P601 conflict delta nonzero")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "p481_deltas", [3, 3, 0, 0, 0, 0]) if r["slot_arm"] == "sefer_cache2g" else None), "P601 prefault counters active")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "p381_large_cache_hits_delta", 0) if r["slot_arm"] == "sefer_thp2_cache2g_prefix" else None), "P601 prefix zero hits")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "p381_large_cache_hits_delta", 7) if r["slot_arm"] == "sefer_thp2_cache2g_prefix" else None), "P601 prefix hits/P481 mismatch")
    expect_fail("large_dense", lambda out, s: edit_diag(out, lambda r: r["p601_cache_stack"].__setitem__(
        "p381_large_cache_hits_delta", 5) if r["slot_arm"] == "sefer_cache2g" else None), "P601 nonprefix hits/P481 mismatch")

    def clean_p601_missing(out, scenario):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_cache2g":
                r.pop("p601_cache_stack")
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    expect_fail("large_dense", clean_p601_missing, "clean missing p601_cache_stack")

    def clean_p601_extra(out, scenario):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_cache2g":
                r["p601_cache_stack"]["p381_large_cache_hits_delta"] = 1
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    expect_fail("large_dense", clean_p601_extra, "clean p601_cache_stack diag field")
    expect_fail("wild", lambda out, s: edit_diag(out, lambda r: r.update(p429_windows=None) if r["slot_arm"] == "sefer" else None), "P429 outside large scenarios")

    def dup(out, scenario):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        rows.append(dict(rows[0]))
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    expect_fail("large_dense", dup, "duplicate rep/arm")

    def wrong_abba(out, scenario):
        # Swap the first two collected records so rep 1 no longer follows the
        # preregistered arm order; the reducer must reject it.
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        rows[0], rows[1] = rows[1], rows[0]
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    expect_fail("large_dense", wrong_abba, "wrong ABBA order")

    def identity(out, scenario):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        rows[0]["checksum"] = "wrong-workload"
        with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    expect_fail("large_dense", identity, "clean/diag workload identity mismatch")

    def malformed(out, scenario):
        with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            f.write('{"rep":1,"slot_arm":"sefer",,"arm":"sefer"}\n')
    expect_fail("large_dense", malformed, "malformed JSON")

    def bad_status(out, scenario):
        # collect-level fixture: run collect once to materialize the REAL
        # artifact set (stdout/status files, journals, host.txt AND the
        # normalized clean/diag JSONL), then corrupt one diag status to rc=2
        # WITHOUT deleting anything.
        collect(scenario, out)
        clean_rows = len(load_jsonl(os.path.join(out, "clean.jsonl")))
        diag_rows = len(load_jsonl(os.path.join(out, "diag.jsonl")))
        need(clean_rows == CLEAN_REPS * len(ARMS) and diag_rows == DIAG_REPS * len(ARMS),
             f"baseline collect must be full: clean={clean_rows} diag={diag_rows}")
        status_path = os.path.join(out, f"diag_{scenario}_sefer_rep1.status")
        open(status_path, "w", encoding="utf-8", newline="\n").write("2\n")
        try:
            collect(scenario, out)
        except Fail as e:
            need("nonzero return code 2" in str(e),
                 f"collect must reject rc=2 specifically, got: {e}")
            need(os.path.exists(os.path.join(out, "diag.jsonl")),
                 "failed collect must not delete the existing diag.jsonl")
            # Restore the corrupted status, re-run collect, and require the
            # full successful collect again (160 clean / 40 diag rows).
            open(status_path, "w", encoding="utf-8", newline="\n").write("0\n")
            collect(scenario, out)
            need(len(load_jsonl(os.path.join(out, "clean.jsonl"))) == CLEAN_REPS * len(ARMS),
                 "restored clean collect must be full again")
            need(len(load_jsonl(os.path.join(out, "diag.jsonl"))) == DIAG_REPS * len(ARMS),
                 "restored diag collect must be full again")
            return
        raise Fail("collect accepted nonzero launch status")

    with tempfile.TemporaryDirectory(prefix="p601-selftest-collect-") as td:
        bad_status(_write_fixtures(os.path.join(td, "large_dense"), "large_dense"), "large_dense")

    try:
        p600.inject_record('{"rep":9}', 1, "sefer", "host")
    except Fail:
        pass
    else:
        raise Fail("injected-key collision accepted")
    # Real-run fixture regression (run 49908764115): counterexample + fixed
    # FORMAT + synthetic/real drift guard. Local import avoids the cycle
    # (p601_fixture imports this module); register the running module so the
    # fixture's Fail class is THIS module's Fail.
    sys.modules.setdefault("p601_slot_tools", sys.modules[__name__])
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import p601_fixture  # noqa: E402
    p601_fixture.selftest()
    print("P601 selftest: PASS (all 4 scenarios, strict collect, fail-closed schema/oracle/identity/ABBA, "
          "2 GiB cache contract, prefix P381 confirmation, additivity, collisions)")


def journal(out, arms, clean_reps, diag_reps):
    """Emit the ABBA launch journals consumed by the p601_slot.yml launches."""
    need(tuple(a.strip() for a in arms.split(",")) == ARMS, "arms must match the preregistered P601 order")
    need(clean_reps == CLEAN_REPS and diag_reps == DIAG_REPS, "reps must be clean=20, diag=5")
    os.makedirs(out, exist_ok=True)
    for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        path = os.path.join(out, series + "_order.txt")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for rep in range(1, reps + 1):
                f.write(f"{rep} " + " ".join(order_for(rep)) + "\n")
        print(f"journal {path}: {reps} reps x {len(ARMS)} arms")


def verify_archive(archive_path, manifest_path):
    """Real-format proof, two layers:
    1. Shared format: the archived clean/diag datasets are loaded via P600's own
       strict `p600.load_jsonl` and validated with P600's actual `p600.check_series`
       on the full archived matrix — the same validator, the same 8 P600 arms.
       Manifest file hashes plus the archive bytes/sha256 and exact member set
       are checked first.
    2. P601 contract: the P601 per-record validators run on every archived
       record of the P601 shared arms (sefer, sefer_control, sefer_thp2,
       sefer_stack_b).
    """
    need(os.path.isfile(archive_path), "archive not found")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    scenario = manifest_entry = None
    base = os.path.basename(archive_path)
    for name, entry in manifest["scenarios"].items():
        if base in (f"p600-{name}.tar.gz", f"{name}.tar.gz") or base.endswith(f"{name}.tar.gz"):
            scenario, manifest_entry = name, entry
    need(scenario is not None, "archive not named in manifest")
    # Exact archive integrity: total bytes and sha256 of the tar.gz itself.
    archive_bytes = open(archive_path, "rb").read()
    need(len(archive_bytes) == manifest_entry["archive_bytes"], f"{scenario}: archive byte count mismatch")
    need(hashlib.sha256(archive_bytes).hexdigest() == manifest_entry["archive_sha256"],
         f"{scenario}: archive sha256 mismatch")
    with tarfile.open(archive_path) as tar:
        members = tar.getmembers()
        need(all(m.isfile() for m in members), f"{scenario}: tar must contain only regular files")
        # Flat layout is canonical, but tolerate a single common leading
        # directory prefix (some archive toolings nest one level).
        names = {m.name for m in members}
        prefix = ""
        if any("/" in n for n in names):
            prefixes = {n.split("/")[0] for n in names if "/" in n}
            # Bind the sole prefix BEFORE `all`: popping inside a generator
            # only works for its first element and fails on the second file.
            need(len(prefixes) == 1, f"{scenario}: tar layout must be flat or one common directory")
            prefix = prefixes.pop() + "/"
            need(all(n.startswith(prefix) for n in names),
                 f"{scenario}: tar layout must be flat or one common directory")
        manifest_members = manifest_entry["members"]
        need(len(members) == manifest_entry["member_count"] == len(manifest_members),
             f"{scenario}: member count mismatch")
        # Exact member set: every archived name must be listed in the manifest
        # and vice versa (no missing, no extra members).
        stripped = {m.name[len(prefix):] if prefix else m.name for m in members}
        need(stripped == set(manifest_members),
             f"{scenario}: member set mismatch; missing={sorted(set(manifest_members) - stripped)} "
             f"extra={sorted(stripped - set(manifest_members))}")
        blobs = {}
        for m in members:
            data = tar.extractfile(m).read()
            key = m.name[len(prefix):] if prefix else m.name
            entry = manifest_members[key]
            need(len(data) == entry["bytes"], f"{scenario}: byte count mismatch for {m.name}")
            need(hashlib.sha256(data).hexdigest() == entry["sha256"],
                 f"{scenario}: sha256 mismatch for {m.name}")
            blobs[key] = data
    host = blobs["host.txt"].decode("utf-8").strip()
    need(bool(host), f"{scenario}: empty host")
    # Layer 1: shared P600 format proof with P600's own loader and validator,
    # on the FULL archived datasets (all 8 P600 arms), not a P601 re-derivation.
    checked = {"clean": 0, "diag": 0}
    with tempfile.TemporaryDirectory(prefix="p601-verify-archive-") as td:
        p600_by = {}
        for series, reps, is_clean in (("clean", CLEAN_REPS, True), ("diag", DIAG_REPS, False)):
            path = os.path.join(td, f"{scenario}-{series}.jsonl")
            with open(path, "wb") as f:
                f.write(blobs[f"{series}.jsonl"])
            rows = p600.load_jsonl(path)  # P600's strict loader, not a local copy
            p600_by[series] = p600.check_series(rows, scenario, reps, is_clean, host)
            # Layer 2: P601 per-record validators on all P601 shared arms.
            shared = [a for a in ARMS if a in p600.ARMS]
            for rep in range(1, reps + 1):
                for label in shared:
                    w = f"{scenario}/{series} {label} rep{rep}"
                    if is_clean:
                        validate_clean(p600_by[series][rep, label], label, w)
                    else:
                        validate_diag(p600_by[series][rep, label], label, w, scenario)
                    checked[series] += 1
    print(f"verify-archive {os.path.basename(archive_path)}: PASS scenario={scenario} "
          f"members={len(members)} archive_sha256={manifest_entry['archive_sha256'][:12]} "
          f"shared_records={checked['clean']}+{checked['diag']} "
          f"(p600.check_series on full archived {len(p600.ARMS)}-arm matrix + P601 validators on "
          f"sefer, sefer_control, sefer_thp2, sefer_stack_b)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    r = sub.add_parser("reduce")
    r.add_argument("--clean", required=True)
    r.add_argument("--diag", required=True)
    r.add_argument("--scenario", required=True)
    r.add_argument("--host-file", required=True)
    c = sub.add_parser("collect")
    c.add_argument("scenario")
    c.add_argument("out")
    j = sub.add_parser("journal")
    j.add_argument("--out", required=True)
    j.add_argument("--arms", required=True)
    j.add_argument("--clean-reps", type=int, required=True)
    j.add_argument("--diag-reps", type=int, required=True)
    v = sub.add_parser("verify-archive")
    v.add_argument("archive")
    v.add_argument("manifest")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest()
        elif a.cmd == "reduce":
            reduce(a.clean, a.diag, a.scenario, a.host_file)
        elif a.cmd == "collect":
            collect(a.scenario, a.out)
        elif a.cmd == "journal":
            journal(a.out, a.arms, a.clean_reps, a.diag_reps)
        elif a.cmd == "verify-archive":
            verify_archive(a.archive, a.manifest)
        else:
            p.error("use --selftest, journal, collect, reduce, or verify-archive")
    except (Fail, OSError, ValueError, KeyError, TypeError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
