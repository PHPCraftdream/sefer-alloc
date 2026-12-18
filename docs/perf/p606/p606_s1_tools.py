#!/usr/bin/env python3
"""P606 slot-1 strict manual-slot tooling — P601 machinery REUSED BY IMPORT.

Origin and reuse discipline (explicit, per the slot package contract):
this module imports `p601_slot_tools` (docs/perf/p601 placed on sys.path)
and re-uses its machinery verbatim: ABBA order (`order_for`), strict
collect (`collect`), series validation (`check_series`, `validate_clean`,
`validate_diag`), paired statistics (`stats`), retention oracle
(`retention_status`), journal emission (`journal`), fixture writer
(`_write_fixtures` model) and the P600/P426/P427 primitives underneath.

EXACT DIFFS versus P601 (the only edits; everything else is P601 code):
 1. Arm list (module constant override on the p601 module): P606 §7.1 arms
    `sefer, sefer_control, sefer_stack_b, mi, p606_u2, p606_u1m,
    p606_u256k, p606_p256k`. DESIGN GAP (reported): design §7.1 lists 7
    arms WITHOUT `sefer_control`, but the P601 machinery hardcodes the
    control anchor (p601_slot.yml:57 `journal --arms`; control windows in
    the reducer/digest), so `sefer_control` IS included — 8 arms.
 2. Arm-class tables overridden accordingly (REAL-FORM FIX, attempt-1
    regression): the four p606_* arms are stack_b-derived minimal deltas
    (§6.2) — THP arms — but the REAL judge records show them with BOTH P429
    levers OFF and NO large_cache_config (no 2 GiB budget/headroom request;
    hits=0, used_post=null), so they are NOT P429-prefault nor cache-config
    arms here: only `sefer_stack_b` is. `p601.STACK_ARMS` is narrowed to
    {sefer_stack_b} (validate_clean, retention_status, synthetic_record).
    `P601_CACHE_ARMS` is emptied.
 3. THP readback per arm (thin adapted copies of p601.validate_thp AND
    p601.validate_diag): P601 hardcodes ONE THP2 tuple for all THP arms;
    P606 arms lower the minimum (u1m = 1 MiB, u256k/p256k = 256 KiB), so
    the expected tuple is per arm. CONFIRMED DEVIATION (diff 3b): enabled.rs is
    frozen with a hardcoded thp_config emission list (enabled.rs:646-655)
    that excludes the p606_* arms, so real records for those arms carry no
    `thp_config`; correctness is guaranteed judge-internally
    (thp::config_json thp_die, exit 2, before any record is written).
    Therefore a PRESENT thp_config on a p606_* arm is UNEXPECTED (fail
    closed) — the external readback cannot exist for these arms; the
    strict presence checks for the legacy arms (sefer, sefer_control,
    sefer_stack_b, mi) are unchanged.
 4. Reducer (thin adapted copy of p601.reduce): identical control window,
    dense parity/win verdicts, guard verdicts and memory dual rule; the
    P601 additivity contrast is DROPPED (its arms sefer_thp2 /
    sefer_cache2g / sefer_thp2_cache2g are not in this slot).
 5. Fixtures/synthetic records: p601.synthetic_record wrapped to fix the
    per-arm THP minimum and the stack arms' used_post gauge; a fixture
    writer clone uses the wrapper.

The tool never executes the judge. Everything fails closed BEFORE any
judge/price output, exactly as P601 does.
"""
from __future__ import annotations
import argparse
import json
import os
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), os.path.join(PERF, "p601"),
                HERE, REPO]
import p601_slot_tools as p601  # noqa: E402
from p601_slot_tools import need, Fail  # noqa: E402,F402
sys.path.insert(0, HERE)
import p606_digest_rules as rules  # noqa: E402

# --- diff 1/2: arm list and arm-class table overrides ----------------------
# The NATIVE P601 arm list, captured before the override (the real P601
# fixture records still use it).
P601_NATIVE_ARMS = p601.ARMS
ARMS = rules.ARMS
SCENARIOS = p601.SCENARIOS
CLEAN_REPS, DIAG_REPS = p601.CLEAN_REPS, p601.DIAG_REPS
GIB = p601.GIB
STACK_ARMS = {"sefer_stack_b"}   # arms carrying the REAL p600_stack root object
NEW_ARMS = {"p606_u2", "p606_u1m", "p606_u256k", "p606_p256k"}
THP_ARMS = {"sefer_stack_b", *NEW_ARMS}
CACHE_ARMS = {"sefer", "sefer_control", "sefer_stack_b"}
CACHE2G_ARMS = {"sefer_stack_b"}
P601_CACHE_ARMS = set()
TREATMENT_ARMS = rules.TREATMENT_ARMS
# REAL-FORM FIX (attempt-1 regression): the real judge records show the four
# p606_* arms run with BOTH P429 levers OFF (prefault_fresh_large=false,
# prefer_used_large_prefix=false) and WITHOUT a large_cache_config readback
# (no 2 GiB budget/headroom request, hits=0, used_post=null) — only
# sefer_stack_b is a prefault/cache-config arm.
P429_EXPECTED = {"sefer": (False, False), "sefer_control": (False, False),
                 "sefer_stack_b": (True, False), "p606_u2": (False, False),
                 "p606_u1m": (False, False), "p606_u256k": (False, False),
                 "p606_p256k": (False, False)}
# P606 §6.2 minimums (stack_b keeps the THP2 2 MiB; u2 keeps 2 MiB).
THP_MIN_BYTES = {"sefer_stack_b": 2 << 20, "p606_u2": 2 << 20,
                 "p606_u1m": 1 << 20, "p606_u256k": 256 << 10,
                 "p606_p256k": 256 << 10}

p601.ARMS = ARMS
p601.STACK_ARMS = STACK_ARMS
p601.THP_ARMS = THP_ARMS
p601.CACHE_ARMS = CACHE_ARMS
p601.CACHE2G_ARMS = CACHE2G_ARMS
p601.P601_CACHE_ARMS = P601_CACHE_ARMS
p601.P429_EXPECTED = P429_EXPECTED
p601.TREATMENT_ARMS = TREATMENT_ARMS


# --- diff 3: per-arm THP expected tuple + thin adapted validate_thp --------
# DIFF 3b (CONFIRMED deviation): examples/g1_wild_judge/enabled.rs (FROZEN)
# appends the `thp_config` JSON field ONLY to a hardcoded arm list
# (enabled.rs:646-655) that does NOT include the four p606_* arms, so REAL
# slot-1 records for p606_u2/p606_u1m/p606_u256k/p606_p256k will NOT carry
# `thp_config`. Config correctness is still enforced judge-internally:
# thp::config_json fails closed via thp_die (exit 2) BEFORE a record is
# written, so the mere existence of a completed record implies the
# requested THP tuple was verified in-process. This module therefore
# treats a MISSING thp_config on a p606_* arm as acceptable; whenever the
# field IS present (fixtures, future judge emission), it is validated
# STRICTLY exactly as before, including the per-arm min_bytes. Legacy arms
# (sefer, sefer_control, sefer_stack_b, mi) keep the current requirements
# unchanged.
NEW_ARMS = {"p606_u2", "p606_u1m", "p606_u256k", "p606_p256k"}  # (see arm tables)
_P601_EXPECTED_THP = p601.expected_thp


def expected_thp(arm=None):
    """P606 THP tuple: the P601 THP2 shape {mode, min_bytes, budget_bytes,
    gradient} with the CAUTIOUS gradient Debug string, min per arm
    (design §6.2). The extent lever is NOT serialized (diff 3's reported
    gap) — the readback proves the minimum, never the extent."""
    # minima are PREREGISTERED in THP_MIN_BYTES but with the real judge form
    # (no external thp_config readback on p606_* arms) they are NOT observable
    # in slot-1 records; the per-arm tuple stays for documentation/selftest.
    q = _P601_EXPECTED_THP()
    return {**q, "min_bytes": THP_MIN_BYTES[arm]} if arm in THP_MIN_BYTES else q


def validate_thp(rec, arm, what):
    """Thin adapted copy of p601_slot_tools.validate_thp; diffs:
    (i) `want = expected_thp(arm)` (per-arm minimum) instead of the shared
    P601 `expected_thp()` for the legacy THP arms; (ii) diff 3b real-form:
    a p606_* arm must carry NO `thp_config` AT ALL — a present thp_config is
    UNEXPECTED (fail closed): enabled.rs's frozen emission list excludes the
    p606_* arms, so no external readback can exist; the requested tuple is
    verified judge-internally (thp::config_json / thp_die, exit 2, before any
    record is written). Legacy arms (sefer, sefer_control, sefer_stack_b, mi)
    keep the strict P601 requirement unchanged."""
    if arm in NEW_ARMS:
        need("thp_config" not in rec,
             f"{what}: unexpected thp_config (p606 arm: enabled.rs frozen emission "
             "list excludes p606_*; THP config is verified judge-internally)")
        return None
    thp = rec.get("thp_config")
    need(thp is not None, f"{what}: missing thp_config")
    p601.exact(thp, p601.THP_KEYS, f"{what}.thp_config")
    for name in ("requested", "resolved", "process"):
        need(isinstance(thp[name], dict), f"{what}.thp_config.{name}: expected object")
    for k in ("config_conflicts_delta", "tuple_conflicts_delta",
              "advised_bytes_delta", "charged_bytes_delta"):
        p601.integer(thp[k], f"{what}.thp_config.{k}")
    need(thp["config_conflicts_delta"] == thp["tuple_conflicts_delta"] == 0,
         f"{what}: THP config conflict")
    want = expected_thp(arm)
    need(thp["requested"] == thp["resolved"] == thp["process"] == want,
         f"{what}: THP request mismatch")
    return thp


p601.expected_thp = expected_thp
p601.validate_thp = validate_thp


def validate_diag(rec, arm, what, scenario):
    """Thin adapted copy of p601_slot_tools.validate_diag. Verbatim except
    the REAL-FORM branches: a p606_* arm carries NO `p600_stack` and NO
    `thp_config` (enabled.rs frozen emission list, ERRATA E5) — both are
    REQUIRED on sefer_stack_b and UNEXPECTED on the p606_* arms; likewise
    the root `thp_advised_bytes_delta` is OPTIONAL for the p606_* arms (same
    frozen emission list) and, when present, strictly integer-validated:
    (a) in the non-phase scenarios no advice oracle applies to the p606_*
    arms (there is no thp_config to compare against); (b) in `phase` a
    p606_* advice value is DESCRIPTIVE ONLY (no ==0 gate — no prediction is
    made for u2/u1m; the digest records it descriptively in the GENERATED
    oracles section). Legacy arms (sefer, sefer_control, sefer_stack_b, mi)
    are unchanged and fail closed."""
    p429_active = scenario in {"large", "large_dense"}
    if p429_active:
        act = rec.get("p429_activation")
        need(act is not None, f"{what}: missing p429_activation")
        hits = p601.integer(rec.get("p381_large_cache_hits_delta"),
                            f"{what}.p381_large_cache_hits_delta")
        p601.validate_p429(act, arm, what, hits)
        p601.validate_windows(rec, scenario, what)
    else:
        need("p429_activation" not in rec and "p429_windows" not in rec,
             f"{what}: unexpected P429 fields outside large scenarios")
    if arm in STACK_ARMS:
        p601.p600.validate_stack(rec.get("p600_stack"), arm, what, True)
    elif "p600_stack" in rec:
        raise Fail(f"{what}: unexpected p600_stack (p606 arm: real records carry "
                   "no P600 stack; the stack is validated judge-internally)")
    if arm in P601_CACHE_ARMS:
        p601.validate_p601_stack(rec.get("p601_cache_stack"), arm, what, True)
    elif "p601_cache_stack" in rec:
        raise Fail(f"{what}: unexpected p601_cache_stack")
    if arm in CACHE_ARMS:
        p601.validate_cache(rec.get("large_cache_config"), arm, what)
    else:
        need("large_cache_config" not in rec, f"{what}: unexpected large_cache_config")
    hits = p601.integer(rec.get("p381_large_cache_hits_delta"),
                        f"{what}.p381_large_cache_hits_delta")
    used_post = rec.get("sefer_large_cache_used_post")
    if arm in CACHE_ARMS:
        p601.integer(used_post, f"{what}.sefer_large_cache_used_post")
        if scenario != "phase":
            need(hits > 0, f"{what}: cache-config arm needs positive P381 hits in {scenario}")
    else:
        need(used_post is None, f"{what}: {arm} sefer_large_cache_used_post must be null")
        need(hits == 0, f"{what}: {arm} has no large cache; P381 hits must be zero")
    thp = None
    if arm in THP_ARMS:
        thp = validate_thp(rec, arm, what)  # None for p606_* (no thp_config allowed)
    elif "thp_config" in rec:
        raise Fail(f"{what}: unexpected thp_config")
    if thp is not None or "thp_advised_bytes_delta" in rec:
        advice = p601.integer(rec.get("thp_advised_bytes_delta"),
                              f"{what}.thp_advised_bytes_delta")
    else:
        advice = None   # p606_* real form: root THP delta is optional (frozen emission list)
    if thp is not None:
        need(advice == thp["advised_bytes_delta"], f"{what}: THP advice delta mismatch")
    if scenario == "phase":
        if advice is not None and arm not in NEW_ARMS:
            need(advice == 0, f"{what}: phase THP advice must be zero for legacy arms")
        # p606_* in phase: recorded DESCRIPTIVELY (digest oracles section); no
        # ==0 gate, no prediction for u2/u1m.
    elif thp is not None:
        need(advice > 0, f"{what}: {arm} needs positive THP advice in {scenario}")
    if arm in STACK_ARMS:
        stack = rec["p600_stack"]
        need(stack["p381_large_cache_hits_delta"] == rec["p381_large_cache_hits_delta"],
             f"{what}: P600/root P381 mismatch")
        need(stack["sefer_large_cache_used_post"] == rec["sefer_large_cache_used_post"],
             f"{what}: P600/root used gauge mismatch")
    if arm in P601_CACHE_ARMS:
        stack = rec["p601_cache_stack"]
        need(stack["p381_large_cache_hits_delta"] == rec["p381_large_cache_hits_delta"],
             f"{what}: P601/root P381 mismatch")
        need(stack["sefer_large_cache_used_post"] == rec["sefer_large_cache_used_post"],
             f"{what}: P601/root used gauge mismatch")


p601.validate_diag = validate_diag   # adapted copy (diff 3b); validate_clean unchanged


# --- diff 5: P606 synthetic record + fixture writer ------------------------
def synthetic_record(scenario, label, seed, diag):
    """p601_slot_tools.synthetic_record wrapped with the P606 REAL-FORM fix:
    a p606_* arm carries NO `p600_stack` and NO `thp_config` (enabled.rs
    frozen emission list; judge-internal config verification), so both keys
    are REMOVED — the synthetic shape equals the real attempt-1 records.
    sefer_stack_b keeps the full P601 shape verbatim."""
    r = p601.synthetic_record(scenario, label, seed, diag)
    if label in NEW_ARMS:
        r.pop("p600_stack", None)
        r.pop("thp_config", None)
    return r


def _write_fixtures(root, scenario):
    """Clone of p601_slot_tools._write_fixtures using the P606 record
    wrapper (diff 5); structure, journals and status files identical."""
    os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "host.txt"), "w", encoding="utf-8", newline="\n").write("synthetic-host\n")
    for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        with open(os.path.join(root, series + "_order.txt"), "w", encoding="utf-8", newline="\n") as f:
            for rep in range(1, reps + 1):
                f.write(f"{rep} " + " ".join(p601.order_for(rep)) + "\n")
        for rep in range(1, reps + 1):
            for arm in p601.order_for(rep):
                rec = synthetic_record(scenario, arm, 100 + rep, series == "diag")
                need(not ({"rep", "slot_arm", "host"} & set(rec)), "fixture leaked injected keys")
                base = os.path.join(root, f"{series}_{scenario}_{arm}_rep{rep}")
                with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
                    f.write("RESULT fake_judge=true\n" + json.dumps(rec, separators=(",", ":")) + "\n")
                with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
                    f.write("0\n")
    return root


# --- diff 4: P606 reducer (thin adapted copy of p601.reduce) ---------------
def reduce(clean_path, diag_path, scenario, host_path):
    """Thin adapted copy of p601_slot_tools.reduce. Verbatim: validation
    order (all fail-closed checks BEFORE any judge/price output), control
    anchor gating, dense parity/win lines, guard lines, memory dual rule.
    Diffs: (i) no additivity contrast (its P601 arms are not in this
    slot); (ii) verdict strings come from the frozen p606_digest_rules."""
    import math
    need(scenario in SCENARIOS, "invalid scenario")
    host = open(host_path, encoding="utf-8").read().strip()
    need(bool(host), "empty host identity")
    clean = p601.check_series(p601.load_jsonl(clean_path), scenario, CLEAN_REPS, True, host)
    diag = p601.check_series(p601.load_jsonl(diag_path), scenario, DIAG_REPS, False, host)
    for rep in range(1, DIAG_REPS + 1):
        for arm in ARMS:
            keys = ("seed", "scale", "ops", "checksum")
            need(tuple(clean[rep, arm][k] for k in keys) == tuple(diag[rep, arm][k] for k in keys),
                 f"rep {rep} {arm}: clean/diag workload identity mismatch")
    times = {a: [clean[r, a]["ns_per_op"] for r in range(1, 21)] for a in ARMS}
    print(f"scenario={scenario} host={host}; clean=20, diag=5; diagnostic wall time NOT USED")
    retention = p601.retention_status(diag, scenario)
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
    scontrol = p601.stats(times[rules.CONTROL_ARM], times[rules.BASE_ARM], "sefer_control/sefer")
    trusted = rules.control_ok(scontrol["ci_lo"], scontrol["ci_hi"])
    print(f"control CI=[{scontrol['ci_lo']:.6f},{scontrol['ci_hi']:.6f}] in [0.98,1.02]: "
          f"{'PASS' if trusted else 'timing UNKNOWN'}")
    if scenario == "large_dense":
        for arm in TREATMENT_ARMS:
            parity = p601.stats(times[arm], times[rules.REFERENCE_ARM], f"{arm}/mi")
            win = p601.stats(times[arm], times[rules.BASE_ARM], f"{arm}/sefer")
            print(f"dense {arm} vs mi parity upper<=1.10: "
                  f"{'PASS' if trusted and rules.parity_pass(parity['ci_hi']) else ('UNKNOWN' if not trusted else 'NO')} "
                  f"CI=[{parity['ci_lo']:.6f},{parity['ci_hi']:.6f}]")
            print(f"dense {arm} vs sefer >=5% win upper<=0.95: "
                  f"{'PASS' if trusted and rules.dense_win_pass(win['ci_hi']) else ('UNKNOWN' if not trusted else 'NO')} "
                  f"CI=[{win['ci_lo']:.6f},{win['ci_hi']:.6f}]")
    if scenario in {"large", "wild", "phase"}:
        for arm in TREATMENT_ARMS:
            guard = p601.stats(times[arm], times[rules.BASE_ARM], f"guard {arm}/sefer")
            print(f"{scenario} {arm}/sefer upper<=1.00: "
                  f"{rules.guard_verdict(guard['ci_hi'], trusted)} "
                  f"CI=[{guard['ci_lo']:.6f},{guard['ci_hi']:.6f}]")
    meds = {}
    for arm in ARMS:
        meds[arm] = statistics.median([clean[r, arm]["peak_rss"] for r in range(1, 21)])
    for arm in ARMS:
        need(all(math.isfinite(v) for v in (meds[arm], meds[rules.REFERENCE_ARM])),
             "memory median must be finite")
        print(rules.memory_verdict_line(arm, meds[arm], meds[rules.REFERENCE_ARM]))
    if scenario == "large_dense" and trusted:
        parity_hi = {a: p601.stats(times[a], times[rules.REFERENCE_ARM], f"{a}/mi")["ci_hi"]
                     for a in TREATMENT_ARMS}
        win_hi = {a: p601.stats(times[a], times[rules.BASE_ARM], f"{a}/sefer")["ci_hi"]
                  for a in TREATMENT_ARMS}
        for arm in TREATMENT_ARMS:
            breach = rules.memory_breach(meds[arm], meds[rules.REFERENCE_ARM])[0]
            print(f"decision[{arm}]: {rules.time_decision(arm, parity_hi[arm], win_hi[arm], breach, True)}")
    for arm in ARMS:
        print(f"mechanism[{arm}]: {json.dumps([diag[r, arm] for r in range(1, 6)], sort_keys=True)}")
    print("RESULT UNDER FLAG; no default change")


# Re-export the P601 machinery under its P601 names (single implementation).
order_for = p601.order_for
load_jsonl = p601.load_jsonl
collect = p601.collect
journal = p601.journal
check_series = p601.check_series
validate_clean = p601.validate_clean
validate_diag = p601.validate_diag
stats = p601.stats
retention_status = p601.retention_status
strict_json_loads = p601.strict_json_loads
tcrit_975 = p601.tcrit_975


# --- selftest --------------------------------------------------------------
def selftest():
    need(len(ARMS) == 8 and len(set(ARMS)) == 8, "arm count")
    need(order_for(1) == ARMS and order_for(2) == tuple(reversed(ARMS)), "ABBA order")
    label_total = {a: 0 for a in ARMS}
    label_half = {a: [0, 0] for a in ARMS}
    for r in range(1, CLEAN_REPS + 1):
        shifted = ARMS[((r - 1) // 2) % len(ARMS):] + ARMS[:((r - 1) // 2) % len(ARMS)]
        want = tuple(reversed(shifted)) if r % 2 == 0 else shifted
        need(order_for(r) == want, f"ABBA cyclic order at rep {r}")
        for pos, label in enumerate(order_for(r)):
            label_total[label] += 1
            label_half[label][0 if pos < len(ARMS) // 2 else 1] += 1
    need(all(v == CLEAN_REPS for v in label_total.values()), "ABBA per-label total")
    need(all(half == CLEAN_REPS // 2 for halfs in label_half.values() for half in halfs),
         "ABBA per-half slot balance")
    need(set(P429_EXPECTED) == set(ARMS) - {"mi"}, "arm tables")
    need(journal_arms_match(), "journal arm string")
    # Frozen thresholds appear verbatim in the rule constants.
    need(rules.PARITY_UPPER_MAX == 1.10 and rules.WIN_UPPER_MAX == 0.95
         and rules.GUARD_UPPER_MAX == 1.00 and rules.CONTROL_WINDOW == (0.98, 1.02)
         and rules.MEM_RATIO_MAX == 1.10 and rules.MEM_DELTA_MAX_BYTES == 64 * 1048576,
         "frozen threshold constants drifted")
    # Per-arm THP minima (diff 3).
    need(expected_thp("p606_u1m")["min_bytes"] == 1 << 20
         and expected_thp("p606_u256k")["min_bytes"] == 256 << 10
         and expected_thp("p606_p256k")["min_bytes"] == 256 << 10
         and expected_thp("p606_u2")["min_bytes"] == 2 << 20
         and expected_thp("p606_u2") == expected_thp("sefer_stack_b"),
         "per-arm THP minima wrong")
    # Full collect+reduce for every scenario on synthetic fixtures.
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(prefix="p606-s1-selftest-") as td:
        for scenario in SCENARIOS:
            out = _write_fixtures(os.path.join(td, scenario), scenario)
            collect(scenario, out)
            need(len(load_jsonl(os.path.join(out, "clean.jsonl"))) == CLEAN_REPS * len(ARMS),
                 "clean collect")
            need(len(load_jsonl(os.path.join(out, "diag.jsonl"))) == DIAG_REPS * len(ARMS),
                 "diag collect")
            buf = StringIO()
            with redirect_stdout(buf):
                reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                       scenario, os.path.join(out, "host.txt"))
            t = buf.getvalue()
            need("RESULT UNDER FLAG" in t and "control CI=" in t, "reduce transcript")
            dense_count = t.count("upper<=1.10") + t.count("upper<=0.95")
            guard_count = t.count("upper<=1.00")
            if scenario == "large_dense":
                need(dense_count == 2 * len(TREATMENT_ARMS) and guard_count == 0,
                     "large_dense verdict lines")
                need(t.count("decision[") == len(TREATMENT_ARMS), "decision lines")
            else:
                need(guard_count == len(TREATMENT_ARMS) and dense_count == 0,
                     f"{scenario}: guard verdict lines")
    # Broken control anchor: every timing verdict becomes UNKNOWN.
    with tempfile.TemporaryDirectory(prefix="p606-s1-selftest-ctl-") as td:
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_control":
                r["ns_per_op"] = r["ns_per_op"] * 1.10
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                   "large_dense", os.path.join(out, "host.txt"))
        broken = buf.getvalue()
        need("timing UNKNOWN" in broken, "broken control anchor must yield timing UNKNOWN")
        verdict_lines = [l for l in broken.splitlines() if "upper<=1.10" in l or "upper<=0.95" in l]
        need(len(verdict_lines) == 2 * len(TREATMENT_ARMS) and all("UNKNOWN" in l for l in verdict_lines),
             "broken control: all dense verdicts UNKNOWN")
    # Synthetic memory-rule controls (synthetic control, not data): both
    # parts / one part failing, through the frozen rule function.
    for name, ok in rules.reachability_report():
        need(ok, "synthetic memory/threshold control failed: " + name)
    # Real-form controls: a p606_* synthetic record carries NEITHER
    # p600_stack NOR thp_config; sefer_stack_b keeps both.
    rec_new = synthetic_record("large_dense", "p606_u1m", 1, True)
    rec_stack = synthetic_record("large_dense", "sefer_stack_b", 1, True)
    need("p600_stack" not in rec_new and "thp_config" not in rec_new,
         "p606 arm real form: no p600_stack/thp_config")
    need("p600_stack" in rec_stack and "thp_config" in rec_stack,
         "stack_b real form: p600_stack/thp_config present")
    # Diff 3b positive: a p606_* record WITHOUT thp_config ... must
    # PASS the full collect+reduce — judge-internal thp_die is the oracle.
    with tempfile.TemporaryDirectory(prefix="p606-s1-selftest-nothp-") as td:
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        for series in ("clean.jsonl", "diag.jsonl"):
            rows = load_jsonl(os.path.join(out, series))
            changed = 0
            for r in rows:
                if r["slot_arm"] == "p606_u2":
                    r.pop("thp_config", None)
                    if series == "diag.jsonl":
                        r.pop("thp_advised_bytes_delta", None)
                    changed += 1
            need(changed == (CLEAN_REPS if series == "clean.jsonl" else DIAG_REPS),
                 "diff 3b fixture mutation coverage")
            _write_jsonl(os.path.join(out, series), rows)
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                   "large_dense", os.path.join(out, "host.txt"))
        need("RESULT UNDER FLAG" in buf.getvalue(),
             "diff 3b: missing thp_config on p606_u2 must pass the full reduce")
    # Diff 3b negative: a PRESENT thp_config on a p606_* arm (with any
    # content) must fail closed — the frozen emission list cannot emit it.
    with tempfile.TemporaryDirectory(prefix="p606-s1-selftest-wrongmin-") as td:
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p606_u256k":
                r["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
        try:
            with redirect_stdout(StringIO()):
                reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                       "large_dense", os.path.join(out, "host.txt"))
        except (Fail, OSError):
            pass
        else:
            raise Fail("diff 3b negative accepted: present thp_config on p606 arm passed")
    # Fail-closed negatives (adapted subset of the P601 negative battery).
    def expect_fail(scenario, mutate, what):
        with tempfile.TemporaryDirectory(prefix="p606-s1-selftest-neg-") as td:
            out = _write_fixtures(os.path.join(td, scenario), scenario)
            collect(scenario, out)
            mutate(out)
            try:
                with redirect_stdout(StringIO()):
                    reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                           scenario, os.path.join(out, "host.txt"))
            except (Fail, OSError):
                return
            raise Fail("negative accepted: " + what)

    def wrong_abba(out):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        rows[0], rows[1] = rows[1], rows[0]
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
    expect_fail("large_dense", wrong_abba, "wrong ABBA order")

    def dup(out):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        rows.append(dict(rows[0]))
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
    expect_fail("large_dense", dup, "duplicate rep/arm")

    def bad_min(out):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_stack_b":
                r["thp_config"]["requested"]["min_bytes"] = 1 << 20
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
    expect_fail("large_dense", bad_min, "per-arm THP minimum mismatch (stack_b)")

    def add_p600_stack(out):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p606_u2":
                r["p600_stack"] = {"requested": {}, "publication": {}, "resolved": {}}
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
    expect_fail("large_dense", add_p600_stack, "unexpected p600_stack on a p606 arm")

    def add_thp_config(out):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p606_u2":
                r["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
    expect_fail("large_dense", add_thp_config, "unexpected thp_config on a p606 arm")

    def unknown_arm(out):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p606_u2":
                r.update(slot_arm="sefer_thp2", arm="sefer_thp2")
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
    expect_fail("large_dense", unknown_arm, "P601 arm label rejected in P606 slot")
    print("P606 slot-1 selftest: PASS (8-arm ABBA, strict collect, real p606 arm "
          "form [no p600_stack/thp_config], control anchor gating, "
          "frozen-rule verdicts, memory both-parts controls, "
          "fail-closed negatives)")


def journal_arms_match():
    return ",".join(ARMS) == ("sefer,sefer_control,sefer_stack_b,mi,"
                              "p606_u2,p606_u1m,p606_u256k,p606_p256k")


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")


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
        else:
            p.error("use --selftest, journal, collect, or reduce")
    except (Fail, OSError, ValueError, KeyError, TypeError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
