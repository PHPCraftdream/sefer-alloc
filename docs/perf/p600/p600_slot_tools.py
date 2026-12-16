#!/usr/bin/env python3
"""P600 strict manual-slot JSON validator and paired reducer (stdlib only).

The tool never executes the judge. Raw stdout JSON is transformed into JSONL
with only rep, slot_arm, and host injected; duplicate JSON keys/collisions fail.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"), REPO]
from p426_slot_tools import Fail, strict_json_loads  # noqa: E402
from p427_slot_tools import paired_stats, tcrit_975  # noqa: E402,F401

ARMS = ("sefer", "sefer_control", "sefer_thp2", "sefer_prefault", "sefer_stack_a", "sefer_stack_b", "sefer_stack_c", "mi")
SCENARIOS = ("large_dense", "large", "wild", "phase")
CLEAN_REPS, DIAG_REPS = 20, 5
P429_KEYS = {"applicable", "requested", "publication", "resolved", "independent_p381_large_cache_hits_delta", "config_conflicts_delta", "counters", "supported_kernel"}
P429_CONFIG_KEYS = {"prefault_fresh_large", "prefer_used_large_prefix"}
P429_COUNTER_KEYS = {"prefault_eligible_calls", "prefault_kernel_accepted", "prefault_refusals", "prefix_hits", "prefix_deviations"}
THP_KEYS = {"requested", "resolved", "process", "config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta"}
STACK_KEYS = {"requested", "publication", "resolved", "p381_large_cache_hits_delta", "sefer_large_cache_used_post", "p481_deltas"}
STACK_CFG = {"prefault_fresh_large", "prefer_used_large_prefix"}
STACK_LABELS = {"sefer_stack_a", "sefer_stack_b", "sefer_stack_c"}
THP_LABELS = {"sefer_thp2", *STACK_LABELS}
SEFER_LABELS = set(ARMS) - {"mi"}


def need(test, message):
    if not test: raise Fail(message)

def integer(v, what, minimum=0):
    need(isinstance(v, int) and not isinstance(v, bool) and v >= minimum, f"{what}: expected integer >= {minimum}")
    return v

def number(v, what, positive=False):
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and (v > 0 if positive else v >= 0), f"{what}: invalid finite number")
    return float(v)

def exact(obj, keys, what):
    need(isinstance(obj, dict) and set(obj) == set(keys), f"{what}: exact keys required")

def inject_record(text, rep, arm, host, what="record"):
    rec = strict_json_loads(text, what)
    need(isinstance(rec, dict), f"{what}: expected JSON object")
    for key, value in (("rep", rep), ("slot_arm", arm), ("host", host)):
        need(key not in rec, f"{what}: injected key collision: {key}")
        rec[key] = value
    return rec

def expected_thp(arm):
    # THP2 gradient is CAUTIOUS (crates/core/sefer-policy/src/policy/large_thp/large_thp_gradient.rs:92,
    # custom(2,5,5,0,214748365,5,4,Linear)); thp.rs:795+ serializes it via Debug, not "Cautious".
    # Exact string emitted by the judge:
    gradient = "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, curve: Linear }"
    # Judge emits exactly these four request fields (no extent/origins); see thp.rs serialization.
    base = {"mode":"Always", "min_bytes": 8 << 20, "budget_bytes":0, "gradient":gradient}
    thp2 = {**base, "min_bytes":2 << 20}
    if arm == "sefer_thp2": return thp2
    if arm in STACK_LABELS: return thp2
    return base

def validate_thp(rec, arm, what):
    thp = rec.get("thp_config")
    need(thp is not None, f"{what}: missing thp_config")
    exact(thp, THP_KEYS, f"{what}.thp_config")
    for name in ("requested", "resolved", "process"):
        need(isinstance(thp[name], dict), f"{what}.thp_config.{name}: expected object")
    for k in ("config_conflicts_delta", "tuple_conflicts_delta", "advised_bytes_delta", "charged_bytes_delta"):
        integer(thp[k], f"{what}.thp_config.{k}")
    need(thp["config_conflicts_delta"] == thp["tuple_conflicts_delta"] == 0, f"{what}: THP config conflict")
    # Exact inner tuple key set and values: the judge emits exactly
    # {mode,min_bytes,budget_bytes,gradient}; loose per-key matching would accept
    # legacy extent/origins or "Cautious" schema drift.
    need(thp["requested"] == thp["resolved"] == thp["process"] == expected_thp(arm), f"{what}: THP request mismatch")
    return thp

def validate_p429(act, arm, what):
    exact(act, P429_KEYS, f"{what}.p429_activation")
    if arm == "mi":
        need(act["applicable"] is False, f"{what}: mi P429 must be n/a")
        for k in P429_KEYS - {"applicable"}: need(act[k] is None, f"{what}: mi {k} must be null")
        return None
    need(act["applicable"] is True, f"{what}: P429 not applicable")
    for key in ("requested", "publication", "resolved"): exact(act[key], P429_CONFIG_KEYS, f"{what}.p429.{key}")
    expected = (arm in {"sefer_prefault", *STACK_LABELS}, arm == "sefer_stack_c")
    config = dict(zip(("prefault_fresh_large", "prefer_used_large_prefix"), expected))
    need(act["requested"] == act["publication"] == act["resolved"] == config, f"{what}: P429 request/publication/resolution mismatch")
    integer(act["config_conflicts_delta"], f"{what}.p429 conflict")
    need(act["config_conflicts_delta"] == 0, f"{what}: P429 config conflict")
    need(isinstance(act["supported_kernel"], bool), f"{what}: supported_kernel must be bool")
    exact(act["counters"], P429_COUNTER_KEYS, f"{what}.p429 counters")
    for k, v in act["counters"].items(): integer(v, f"{what}.p429.{k}")
    need(integer(act["independent_p381_large_cache_hits_delta"], f"{what}.p429 independent hits") >= 0, "invalid P381 delta")
    c = act["counters"]
    if expected[0]:
        if act["supported_kernel"]:
            need(c["prefault_eligible_calls"] > 0 and c["prefault_kernel_accepted"] == c["prefault_eligible_calls"] and c["prefault_refusals"] == 0, f"{what}: prefault oracle failed")
    else:
        need((c["prefault_eligible_calls"], c["prefault_kernel_accepted"], c["prefault_refusals"]) == (0, 0, 0), f"{what}: OFF prefault counters nonzero")
    if expected[1]:
        need(c["prefix_hits"] > 0 and c["prefix_deviations"] > 0 and c["prefix_deviations"] <= c["prefix_hits"], f"{what}: prefix oracle failed")
        need(act["independent_p381_large_cache_hits_delta"] == c["prefix_hits"], f"{what}: P381/P481 hit mismatch")
    else:
        need(c["prefix_hits"] == c["prefix_deviations"] == 0, f"{what}: OFF prefix counters nonzero")
    return act

def validate_cache(cfg, arm, what):
    keys = {"raw_requested_budget_bytes", "raw_requested_headroom_bytes", "expected_decay_rate_bp", "expected_decay_interval_ms", "fixed_reuse_factor", "saved_budget_bytes", "effective_budget_bytes", "resolved_headroom_bytes", "resolved_decay_rate_bp", "resolved_decay_interval_ms", "resolved_reuse_factor", "slots", "cached_used_bytes", "config_conflicts_delta"}
    exact(cfg, keys, f"{what}.large_cache_config")
    for k in keys - {"slots"}:
        if cfg[k] is not None: integer(cfg[k], f"{what}.large_cache_config.{k}")
    exact(cfg["slots"], {"active_extension", "total"}, f"{what}.large_cache_config.slots")
    for v in cfg["slots"].values():
        if v is not None: integer(v, f"{what}.large_cache_config.slots")
    need(cfg["config_conflicts_delta"] == 0, f"{what}: cache config conflict")
    expected_raw = (2 << 30) if arm in {"sefer_stack_b", "sefer_stack_c"} else None
    if arm in {"sefer", "sefer_control", *STACK_LABELS}:
        need(cfg["raw_requested_budget_bytes"] == expected_raw and cfg["raw_requested_headroom_bytes"] == expected_raw, f"{what}: cache raw request mismatch")
    if arm in {"sefer_stack_b", "sefer_stack_c"}:
        need(cfg["saved_budget_bytes"] == cfg["effective_budget_bytes"] == cfg["resolved_headroom_bytes"] == (2 << 30), f"{what}: 2 GiB cache config mismatch")
    return cfg

def validate_stack(obj, arm, what, diag):
    need(isinstance(obj, dict), f"{what}: missing p600_stack")
    keys = STACK_KEYS if diag else {"requested", "publication", "resolved"}
    exact(obj, keys, f"{what}.p600_stack")
    for k in ("requested", "publication", "resolved"): exact(obj[k], STACK_CFG, f"{what}.p600_stack.{k}")
    request = {"prefault_fresh_large": True, "prefer_used_large_prefix": arm == "sefer_stack_c"}
    need(obj["requested"] == obj["publication"] == obj["resolved"] == request, f"{what}: P600 stack publication/readback mismatch")
    if diag:
        for k in ("p381_large_cache_hits_delta", "sefer_large_cache_used_post"): integer(obj[k], f"{what}.p600_stack.{k}")
        ds = obj["p481_deltas"]
        need(isinstance(ds, list) and len(ds) == 6, f"{what}: P481 deltas must be six entries")
        for v in ds: integer(v, f"{what}.p481_deltas")
        need(ds[5] == 0, f"{what}: P481 conflict delta nonzero")
        need(ds[0] > 0 and ds[1] == ds[0] and ds[2] == 0, f"{what}: prefault activation invalid")
        if request["prefer_used_large_prefix"]:
            # With the prefix phase enabled, the P481 prefix slot mirrors the root P381 counter;
            # prefix-off arms carry root hits from the prefault phase only, so ds[3] stays 0.
            need(ds[3] == obj["p381_large_cache_hits_delta"], f"{what}: P381/P481 prefix mismatch")
        else:
            need(ds[3] == ds[4] == 0, f"{what}: prefix counters unexpectedly active")
    return obj

def validate_diag(rec, arm, what, scenario):
    p429_active = scenario in {"large", "large_dense"}
    p429 = rec.get("p429_activation")
    if p429_active:
        need(p429 is not None, f"{what}: missing p429_activation")
        p429 = validate_p429(p429, arm, what)
        windows = rec.get("p429_windows")
        exact(windows, {"alloc", "write", "free"}, f"{what}.p429_windows")
        for phase in ("alloc", "write", "free"):
            exact(windows[phase], {"ns", "count", "bytes"}, f"{what}.p429_windows.{phase}")
            for k, v in windows[phase].items(): integer(v, f"{what}.p429_windows.{phase}.{k}")
        need(windows["alloc"]["count"] == windows["free"]["count"] and windows["alloc"]["bytes"] == windows["free"]["bytes"], f"{what}: P429 alloc/free mismatch")
        need(windows["write"]["bytes"] == windows["write"]["count"], f"{what}: P429 write count/bytes mismatch")
        if scenario == "large_dense": need(windows["write"]["count"] > 0, f"{what}: dense write window empty")
        else: need(windows["write"] == {"ns": 0, "count": 0, "bytes": 0}, f"{what}: large write window must be zero")
    else:
        need("p429_activation" not in rec and "p429_windows" not in rec, f"{what}: unexpected P429 fields outside large scenarios")
    if arm in STACK_LABELS: validate_stack(rec.get("p600_stack"), arm, what, True)
    elif "p600_stack" in rec: raise Fail(f"{what}: unexpected p600_stack")
    cache = rec.get("large_cache_config")
    if arm in {"sefer", "sefer_control", *STACK_LABELS}: validate_cache(cache, arm, what)
    else: need("large_cache_config" not in rec, f"{what}: unexpected large_cache_config")
    # Root counters are emitted in the diagnostic build; mi has no Sefer cache gauge.
    integer(rec.get("p381_large_cache_hits_delta"), f"{what}.p381_large_cache_hits_delta")
    used_post = rec.get("sefer_large_cache_used_post")
    # The root used gauge is only live where a P600 cache config exists; other arms emit null.
    if arm in {"sefer", "sefer_control", *STACK_LABELS}:
        integer(used_post, f"{what}.sefer_large_cache_used_post")
    else: need(used_post is None, f"{what}: {arm} sefer_large_cache_used_post must be null")
    integer(rec.get("thp_advised_bytes_delta"), f"{what}.thp_advised_bytes_delta")
    if arm in THP_LABELS:
        thp = validate_thp(rec, arm, what)
        need(rec["thp_advised_bytes_delta"] == thp["advised_bytes_delta"], f"{what}: THP advice delta mismatch")
    # Scenario-aware THP advice oracle (P604 data): large/large_dense/wild exercise
    # madvise — every THP-enabled arm (sefer_thp2 and stacks A/B/C) must report
    # strictly positive advice with the root counter matching the config delta
    # (consistency enforced above); baseline/prefault legitimately stay zero.
    # Phase never issues advice — every arm reports zero there
    # (see .rush/p604data/phase/diag.jsonl).
    if scenario == "phase":
        need(rec["thp_advised_bytes_delta"] == 0, f"{what}: phase THP advice must be zero for all arms")
        if arm in THP_LABELS:
            need(thp["advised_bytes_delta"] == 0, f"{what}: phase THP config advised_bytes_delta must be zero")
    elif scenario in {"large_dense", "large", "wild"} and arm in THP_LABELS:
        need(rec["thp_advised_bytes_delta"] > 0, f"{what}: {arm} needs positive THP advice in {scenario}")
    if arm in STACK_LABELS:
        stack = rec["p600_stack"]
        need(stack["p381_large_cache_hits_delta"] == rec["p381_large_cache_hits_delta"], f"{what}: P600/root P381 mismatch")
        need(stack["sefer_large_cache_used_post"] == rec["sefer_large_cache_used_post"], f"{what}: P600/root used gauge mismatch")

def order_for(rep):
    shift = (rep - 1) // 2
    shifted = ARMS[shift:] + ARMS[:shift]
    return tuple(reversed(shifted)) if rep % 2 == 0 else shifted

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [strict_json_loads(line, f"{path}:{i}") for i, line in enumerate(f, 1) if line.strip()]

def check_series(rows, scenario, reps, clean, host):
    need(len(rows) == reps * len(ARMS), f"{scenario}: wrong record count")
    by = {}; seq = {r: [] for r in range(1, reps + 1)}; identity = {}
    for i, row in enumerate(rows):
        w = f"{scenario} row {i}"
        need(isinstance(row, dict), f"{w}: not object")
        rep, label = row.get("rep"), row.get("slot_arm")
        need(isinstance(rep, int) and not isinstance(rep, bool) and 1 <= rep <= reps, f"{w}: invalid rep")
        need(label in ARMS, f"{w}: unknown label")
        need((rep, label) not in by, f"{w}: duplicate rep/arm")
        by[rep, label] = row; seq[rep].append(label)
        need(row.get("host") == host and row.get("scenario") == scenario, f"{w}: host/scenario mismatch")
        need(row.get("arm") == ("sefer" if label == "sefer_control" else label), f"{w}: arm identity mismatch")
        for k in ("seed", "scale", "ops", "checksum"): need(k in row and row[k] is not None, f"{w}: missing {k}")
        ident = tuple(row[k] for k in ("seed", "scale", "ops", "checksum"))
        if rep in identity: need(ident == identity[rep], f"{w}: workload identity mismatch")
        identity[rep] = ident
        if clean:
            for k in ("p429_activation", "p429_windows"): need(k not in row, f"{w}: diag-only P429 field in clean")
            number(row.get("ns_per_op"), f"{w}.ns_per_op", True); integer(row.get("peak_rss"), f"{w}.peak_rss", 1)
            if label in THP_LABELS: validate_thp(row, label, w)
            elif "thp_config" in row: raise Fail(f"{w}: unexpected thp_config")
            if label in STACK_LABELS: validate_stack(row.get("p600_stack"), label, w, False)
            elif "p600_stack" in row: raise Fail(f"{w}: unexpected p600_stack")
        else: validate_diag(row, label, w, scenario)
    for r in range(1, reps + 1): need(tuple(seq[r]) == order_for(r), f"{scenario}: ABBA order mismatch at rep {r}")
    need(set(by) == {(r, a) for r in range(1, reps + 1) for a in ARMS}, f"{scenario}: incomplete matrix")
    return by

def stats(nums, dens, label):
    need(len(nums) == len(dens) == CLEAN_REPS, f"{label}: exactly 20 pairs required")
    for i, (n, d) in enumerate(zip(nums, dens), 1): number(n, f"{label} numerator {i}", True); number(d, f"{label} denominator {i}", True)
    out = paired_stats(nums, dens, label)
    need(len(out["ratios"]) == CLEAN_REPS and all(math.isfinite(x) and x > 0 for x in out["ratios"]), f"{label}: invalid ratio arithmetic")
    need(math.isfinite(out["ci_lo"]) and math.isfinite(out["ci_hi"]) and out["ci_lo"] <= out["ci_hi"], f"{label}: invalid CI")
    return out

def additivity(sefer, thp2, prefault, stack_a):
    logs=[]
    for i, vals in enumerate(zip(stack_a, thp2, prefault, sefer), 1):
        a,b,c,d = [number(v, f"additivity rep{i}", True) for v in vals]
        x=math.log(a)-math.log(b)-math.log(c)+math.log(d)
        need(math.isfinite(x), f"additivity rep{i}: invalid log contrast")
        logs.append(x)
    mean=statistics.fmean(logs); half=tcrit_975(19)*statistics.stdev(logs)/math.sqrt(20)
    lo,hi=mean-half,mean+half
    need(all(math.isfinite(x) for x in (mean,lo,hi)) and lo<=hi, "additivity CI arithmetic invalid")
    return logs,mean,lo,hi

def reduce(clean_path, diag_path, scenario, host_path):
    need(scenario in SCENARIOS, "invalid scenario")
    host=open(host_path, encoding="utf-8").read().strip(); need(bool(host), "empty host identity")
    clean=check_series(load_jsonl(clean_path), scenario, CLEAN_REPS, True, host)
    diag=check_series(load_jsonl(diag_path), scenario, DIAG_REPS, False, host)
    for rep in range(1, DIAG_REPS + 1):
        for arm in ARMS:
            identity_keys = ("seed", "scale", "ops", "checksum")
            need(tuple(clean[rep, arm][k] for k in identity_keys) == tuple(diag[rep, arm][k] for k in identity_keys), f"rep {rep} {arm}: clean/diag workload identity mismatch")
    retention = {}
    for rep in range(1, DIAG_REPS + 1):
        base_cfg = diag[rep, "sefer"].get("large_cache_config")
        base_headroom = base_cfg.get("resolved_headroom_bytes") if isinstance(base_cfg, dict) else None
        for arm in STACK_LABELS:
            stack_obj = diag[rep, arm].get("p600_stack")
            if base_headroom is None:
                retention[rep, arm] = "UNKNOWN: baseline headroom unavailable"
            else:
                retention[rep, arm] = ("ACTIVE" if stack_obj["sefer_large_cache_used_post"] > base_headroom else "UNKNOWN: used_post <= default headroom")
    timing={a:[clean[r,a]["ns_per_op"] for r in range(1,21)] for a in ARMS}
    times = timing
    print(f"scenario={scenario} host={host}; clean=20, diag=5; diagnostic wall time NOT USED")
    scontrol=stats(times["sefer_control"],times["sefer"],"sefer_control/sefer")
    control_ok=scontrol["ci_lo"]>=.98 and scontrol["ci_hi"]<=1.02
    print(f"control CI=[{scontrol['ci_lo']:.6f},{scontrol['ci_hi']:.6f}] in [0.98,1.02]: {'PASS' if control_ok else 'UNKNOWN'}")
    for arm in ("sefer_stack_a","sefer_stack_b","sefer_stack_c"):
        parity=stats(times[arm],times["mi"],f"{arm}/mi")
        win=stats(times[arm],times["sefer"],f"{arm}/sefer")
        print(f"{arm} vs mi parity upper<=1.10: {'PASS' if parity['ci_hi']<=1.10 else 'NO'} CI=[{parity['ci_lo']:.6f},{parity['ci_hi']:.6f}]")
        print(f"{arm} vs sefer >=5% win upper<=0.95: {'PASS' if win['ci_hi']<=.95 else 'NO'} CI=[{win['ci_lo']:.6f},{win['ci_hi']:.6f}]")
    for arm in ARMS:
        if arm in {"sefer","sefer_control"}: continue
        guard=stats(times[arm],times["sefer"],f"guard {arm}/sefer")
        verdict="within guard" if guard["ci_hi"]<=1.00 else "price, remains flag"
        print(f"{scenario} {arm}/sefer upper<=1.00: {verdict} CI=[{guard['ci_lo']:.6f},{guard['ci_hi']:.6f}]")
    for arm in ARMS:
        med=statistics.median([clean[r,arm]["peak_rss"] for r in range(1,21)])
        mi=statistics.median([clean[r,"mi"]["peak_rss"] for r in range(1,21)])
        ratio=med/mi; delta=med-mi
        breached=ratio>1.10 and delta>64*1024*1024
        print(f"memory {arm}/mi median peak_rss: ratio={ratio:.6f}, delta_bytes={delta}, breach={breached}")
    logs,mean,lo,hi=additivity(times["sefer"],times["sefer_thp2"],times["sefer_prefault"],times["sefer_stack_a"])
    print(f"additivity log(stack_a)-log(thp2)-log(prefault)+log(sefer): contrasts={logs} mean={mean:.9g} 95% CI=[{lo:.9g},{hi:.9g}]")
    print("mechanism[stack retention]: " + json.dumps({f"rep{rep}/{arm}": value for (rep, arm), value in retention.items()}, sort_keys=True))
    if scenario == "phase":
        for arm in ARMS: print(f"THP advice not exercised in this scenario: arm={arm}")
    for arm in ARMS:
        print(f"mechanism[{arm}]: {json.dumps([diag[r,arm] for r in range(1,6)],sort_keys=True)}")
    print("RESULT UNDER FLAG; no default change")

def selftest():
    need(order_for(1)==ARMS and order_for(2)==tuple(reversed(ARMS)), "ABBA order")
    # Meaningful synthetic P429, P600-stack, and cache schema positives.
    counters={k:0 for k in P429_COUNTER_KEYS}
    act={"applicable":True,"requested":{"prefault_fresh_large":False,"prefer_used_large_prefix":False},"publication":{"prefault_fresh_large":False,"prefer_used_large_prefix":False},"resolved":{"prefault_fresh_large":False,"prefer_used_large_prefix":False},"independent_p381_large_cache_hits_delta":0,"config_conflicts_delta":0,"counters":counters,"supported_kernel":True}
    need(validate_p429(act,"sefer","selftest") is not None,"P429 positive fixture")
    bad=dict(act); bad["requested"]={**act["requested"],"prefault_fresh_large":True}
    try: validate_p429(bad,"sefer","negative")
    except Fail: pass
    else: raise Fail("P429 request mismatch accepted")
    stack={"requested":{"prefault_fresh_large":True,"prefer_used_large_prefix":False},"publication":{"prefault_fresh_large":True,"prefer_used_large_prefix":False},"resolved":{"prefault_fresh_large":True,"prefer_used_large_prefix":False}}
    validate_stack(stack,"sefer_stack_a","selftest",False)
    # THP2 gradient regression: judge emits the Debug form of LargeThpGradient::CAUTIOUS
    # (large_thp_gradient.rs:92, thp.rs:795+); the legacy "Cautious" string must be rejected.
    CAUTIOUS_DEBUG = "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, curve: Linear }"
    def thp_fixture(arm, gradient):
        req={"mode":"Always","min_bytes":2<<20,"budget_bytes":0,"gradient":gradient}
        return {"requested":dict(req),"resolved":dict(req),"process":dict(req),"config_conflicts_delta":0,"tuple_conflicts_delta":0,"advised_bytes_delta":1,"charged_bytes_delta":0}
    for arm in ("sefer_thp2", "sefer_stack_a"):
        validate_thp({"thp_config":thp_fixture(arm,CAUTIOUS_DEBUG)},arm,"selftest")
        legacy_tuple=thp_fixture(arm,"Cautious")
        try: validate_thp({"thp_config":legacy_tuple},arm,"counterfactual")
        except Fail: pass
        else: raise Fail(f"{arm}: legacy 'Cautious' gradient string accepted")
    values=[float(i) for i in range(1,21)]
    st=stats(values,values,"selftest ratio")
    need(st["ci_lo"]<=1<=st["ci_hi"] and math.isclose(st["geomean"],1.0),"paired stats identity")
    logs,mean,lo,hi=additivity(values,values,values,values)
    need(len(logs)==20 and lo<=0<=hi and mean==0,"additivity fixture")
    # Full reducer path with raw-like Sefer/mi/P600/P429 schema; no binaries.
    def cache(arm):
        raw=(2<<30) if arm in {"sefer_stack_b","sefer_stack_c"} else None
        return {"raw_requested_budget_bytes":raw,"raw_requested_headroom_bytes":raw,"expected_decay_rate_bp":None,"expected_decay_interval_ms":None,"fixed_reuse_factor":None,"saved_budget_bytes":raw,"effective_budget_bytes":raw,"resolved_headroom_bytes":raw or 0,"resolved_decay_rate_bp":None,"resolved_decay_interval_ms":None,"resolved_reuse_factor":None,"slots":{"active_extension":None,"total":None},"cached_used_bytes":None,"config_conflicts_delta":0}
    def thp(arm, advised=None):
        req=expected_thp(arm)
        if advised is None: advised=1 if arm in THP_LABELS else 0
        return {"requested":dict(req),"resolved":dict(req),"process":dict(req),"config_conflicts_delta":0,"tuple_conflicts_delta":0,"advised_bytes_delta":advised,"charged_bytes_delta":0}
    def activation(arm):
        if arm=="mi": return {"applicable":False,"requested":None,"publication":None,"resolved":None,"independent_p381_large_cache_hits_delta":None,"config_conflicts_delta":None,"counters":None,"supported_kernel":None}
        pf=arm in {"sefer_prefault",*STACK_LABELS}; px=arm=="sefer_stack_c"
        c={k:0 for k in P429_COUNTER_KEYS}
        if pf: c.update(prefault_eligible_calls=7,prefault_kernel_accepted=7)
        if px: c.update(prefix_hits=3,prefix_deviations=1)
        cfg={"prefault_fresh_large":pf,"prefer_used_large_prefix":px}
        return {"applicable":True,"requested":dict(cfg),"publication":dict(cfg),"resolved":dict(cfg),"independent_p381_large_cache_hits_delta":3 if px else 0,"config_conflicts_delta":0,"counters":c,"supported_kernel":True}
    def record(rep, arm, diag, phase=False, scenario=None):
        if scenario is None: scenario="phase" if phase else "large_dense"
        rec={"scenario":scenario,"arm":"sefer" if arm=="sefer_control" else arm,"seed":rep,"scale":1,"ops":1000,"checksum":f"ck{rep}","ns_per_op":1000.0+rep+(0 if arm=="sefer" else 1),"peak_rss":200000000+rep}
        if diag:
            rec.update(p381_large_cache_hits_delta=0 if arm in {"mi", "sefer"} else (3 if arm=="sefer_stack_c" else 0),sefer_large_cache_used_post=10 if arm in {"sefer", "sefer_control", *STACK_LABELS} else None,thp_advised_bytes_delta=0 if (phase or arm=="mi") else (1 if arm in THP_LABELS else 0))
            if arm in THP_LABELS: rec["thp_config"]=thp(arm,0 if phase else None)
            if arm in {"sefer", "sefer_control", *STACK_LABELS}: rec["large_cache_config"]=cache(arm)
            if arm in STACK_LABELS:
                pf=7; px=arm=="sefer_stack_c"; hits=3 if px else 0
                rec["p600_stack"]={"requested":{"prefault_fresh_large":True,"prefer_used_large_prefix":px},"publication":{"prefault_fresh_large":True,"prefer_used_large_prefix":px},"resolved":{"prefault_fresh_large":True,"prefer_used_large_prefix":px},"p381_large_cache_hits_delta":hits,"sefer_large_cache_used_post":10,"p481_deltas":[pf,pf,0,hits,1 if px else 0,0]}
            if scenario in {"large", "large_dense"}:
                rec["p429_activation"]=activation(arm)
                rec["p429_windows"]={"alloc":{"ns":100,"count":10,"bytes":4096},"write":{"ns":200,"count":5,"bytes":5 if scenario=="large_dense" else 0},"free":{"ns":50,"count":10,"bytes":4096}}
        else:
            if arm in THP_LABELS: rec["thp_config"]=thp(arm,0 if phase else None)
            if arm in STACK_LABELS:
                px=arm=="sefer_stack_c"
                req={"prefault_fresh_large":True,"prefer_used_large_prefix":px}
                rec["p600_stack"]={"requested":dict(req),"publication":dict(req),"resolved":dict(req)}
        rec.update(rep=rep,slot_arm=arm,host="synthetic-host")
        return rec
    with tempfile.TemporaryDirectory(prefix="p600-selftest-") as td:
        clean_path=os.path.join(td,"clean.jsonl"); diag_path=os.path.join(td,"diag.jsonl"); host_path=os.path.join(td,"host")
        with open(host_path,"w",encoding="utf-8") as f: f.write("synthetic-host\n")
        for path, reps, is_diag in ((clean_path,CLEAN_REPS,False),(diag_path,DIAG_REPS,True)):
            with open(path,"w",encoding="utf-8") as f:
                for rep in range(1,reps+1):
                    for arm in order_for(rep): f.write(json.dumps(record(rep,arm,is_diag),separators=(",",":"))+"\n")
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()): reduce(clean_path,diag_path,"large_dense",host_path)
        rows=load_jsonl(diag_path)
        rows[0]["checksum"]="wrong-workload"
        with open(diag_path,"w",encoding="utf-8") as f:
            for row in rows: f.write(json.dumps(row,separators=(",",":"))+"\n")
        try: reduce(clean_path,diag_path,"large_dense",host_path)
        except Fail: pass
        else: raise Fail("full reducer accepted clean/diag workload identity mismatch")
        rows[0]["checksum"]=f"ck{rows[0]['rep']}"
        with open(diag_path,"w",encoding="utf-8") as f:
            for row in rows: f.write(json.dumps(row,separators=(",",":"))+"\n")
        rows[0].pop("p429_activation")
        with open(diag_path,"w",encoding="utf-8") as f:
            for row in rows: f.write(json.dumps(row,separators=(",",":"))+"\n")
        try: reduce(clean_path,diag_path,"large_dense",host_path)
        except Fail: pass
        else: raise Fail("full reducer accepted missing P429 activation")
        rows[0]["p429_activation"]=activation(rows[0]["slot_arm"])
        rows[0]["arm"]="wrong-identity"
        with open(diag_path,"w",encoding="utf-8") as f:
            for row in rows: f.write(json.dumps(row,separators=(",",":"))+"\n")
        try: reduce(clean_path,diag_path,"large_dense",host_path)
        except Fail: pass
        else: raise Fail("full reducer accepted identity mismatch")
        # Scenario-aware THP advice regression (P604): phase emits zero advice for
        # every arm; large/large_dense/wild must see positive stack A advice.
        def write_fixture(root, phase=False, stack_a_positive=False, scenario=None, zero_arm=None):
            os.makedirs(root,exist_ok=True); clean_path=os.path.join(root,"clean.jsonl"); diag_path=os.path.join(root,"diag.jsonl"); host_path=os.path.join(root,"host")
            with open(host_path,"w",encoding="utf-8") as f: f.write("synthetic-host\n")
            for path,reps,is_diag in ((clean_path,CLEAN_REPS,False),(diag_path,DIAG_REPS,True)):
                with open(path,"w",encoding="utf-8") as f:
                    for rep in range(1,reps+1):
                        for arm in order_for(rep):
                            rec=record(rep,arm,is_diag,phase=phase,scenario=scenario)
                            if is_diag and stack_a_positive and arm=="sefer_stack_a":
                                rec["thp_advised_bytes_delta"]=1; rec["thp_config"]["advised_bytes_delta"]=1
                            if is_diag and zero_arm==arm and arm in THP_LABELS:
                                rec["thp_advised_bytes_delta"]=0; rec["thp_config"]["advised_bytes_delta"]=0
                            f.write(json.dumps(rec,separators=(",",":"))+"\n")
            return clean_path,diag_path,host_path
        with tempfile.TemporaryDirectory(prefix="p600-selftest-thp-") as td2:
            paths=write_fixture(os.path.join(td2,"zero"),phase=True,scenario="phase")
            buf=StringIO()
            with redirect_stdout(buf): reduce(paths[0],paths[1],"phase",paths[2])
            emitted=buf.getvalue()
            need(all(f"THP advice not exercised in this scenario: arm={arm}" in emitted for arm in ARMS),"phase per-arm advice log missing")
            for scenario in ("wild","large_dense","large"):
                same=write_fixture(os.path.join(td2,"zero_"+scenario),phase=True,scenario=scenario)
                try: reduce(same[0],same[1],scenario,same[2])
                except Fail: pass
                else: raise Fail(f"all-zero phase advice accepted in {scenario}")
            pos_paths=write_fixture(os.path.join(td2,"phase_positive"),phase=True,stack_a_positive=True)
            try: reduce(pos_paths[0],pos_paths[1],"phase",pos_paths[2])
            except Fail: pass
            else: raise Fail("positive phase advice accepted")
            mut=write_fixture(os.path.join(td2,"zero_thp2"),scenario="large_dense",zero_arm="sefer_thp2")
            try: reduce(mut[0],mut[1],"large_dense",mut[2])
            except Fail: pass
            else: raise Fail("large_dense accepted zero sefer_thp2 advice despite positive stack A")
    bad_rows=[{"seed":1,"scale":1,"checksum":"x","ops":1,"scenario":"large_dense","arm":"sefer","ns_per_op":1,"peak_rss":1,"thp_config":{}}]
    try: check_series(bad_rows,"large_dense",1,True,"host")
    except Fail: pass
    else: raise Fail("bad clean schema accepted")
    try: inject_record('{"rep":9}',1,"sefer","host")
    except Fail: pass
    else: raise Fail("injected-key collision accepted")
    # Strict launch-status validation: synthetic collect fixtures, no binaries.
    def make_collect_fixture(td, statuses=True, missing_status=None, rc="0", malformed=None, name="collect"):
        out=os.path.join(td,name); os.makedirs(out,exist_ok=True)
        with open(os.path.join(out,"host.txt"),"w",encoding="utf-8") as f: f.write("synthetic-host\n")
        for series,reps in (("clean",CLEAN_REPS),("diag",DIAG_REPS)):
            with open(os.path.join(out,series+"_order.txt"),"w",encoding="utf-8") as f:
                for rep in range(1,reps+1):
                    f.write(str(rep)+" "+" ".join(order_for(rep))+"\n")
            for rep in range(1,reps+1):
                for arm in order_for(rep):
                    base=f"{series}_large_dense_{arm}_rep{rep}"
                    with open(os.path.join(out,base+".stdout"),"w",encoding="utf-8") as f:
                        f.write('{"scenario":"large_dense","arm":"'+("sefer" if arm=="sefer_control" else arm)+'"}\n')
                    if statuses and base!=missing_status:
                        body=malformed if (base==malformed) else rc
                        with open(os.path.join(out,base+".status"),"w",encoding="utf-8") as f: f.write(body+"\n")
        return out
    with tempfile.TemporaryDirectory(prefix="p600-selftest-status-") as td:
        out=make_collect_fixture(td)
        collect("large_dense",out)
        need(len(load_jsonl(os.path.join(out,"clean.jsonl")))==CLEAN_REPS*len(ARMS) and len(load_jsonl(os.path.join(out,"diag.jsonl")))==DIAG_REPS*len(ARMS),"collect fixture wrote full JSONL")
        # Extra status file must be rejected.
        extra=os.path.join(out,"clean_large_dense_sefer_rep2.status.bak")
        os.rename(os.path.join(out,"clean_large_dense_sefer_rep2.status"),extra+".status")
        try: collect("large_dense",out)
        except Fail: pass
        else: raise Fail("collect accepted extra status file set")
        os.rename(extra+".status",os.path.join(out,"clean_large_dense_sefer_rep2.status"))
        # Missing status must be rejected.
        try: collect("large_dense",make_collect_fixture(td,missing_status="diag_large_dense_mi_rep3",name="collect_missing"))
        except Fail: pass
        else: raise Fail("collect accepted missing status file")
        # Nonzero return code must be rejected before writing JSONL.
        out2=make_collect_fixture(td,rc="2",name="collect_nonzero")
        diag_out=os.path.join(out2,"diag.jsonl")
        try: collect("large_dense",out2)
        except Fail: pass
        else: raise Fail("collect accepted nonzero return code")
        need(not os.path.exists(diag_out),"collect wrote diag JSONL despite nonzero rc")
        # Malformed status must be rejected.
        bad_path="clean_large_dense_sefer_rep1.status"
        for body in ("0 1","zero",""):
            out3=make_collect_fixture(td,name="collect_malformed")
            with open(os.path.join(out3,bad_path),"w",encoding="utf-8") as f: f.write(body+"\n")
            try: collect("large_dense",out3)
            except Fail: pass
            else: raise Fail(f"collect accepted malformed status {body!r}")
    print("P600 selftest: PASS (full synthetic reduce, strict launch-status collect, fail-closed schema/identity, paired CI, additivity, ABBA, collisions)")

def collect(scenario, out):
    need(scenario in SCENARIOS, "invalid scenario")
    host_path=os.path.join(out,"host.txt")
    host=open(host_path,encoding="utf-8").read().strip()
    need(bool(host),"empty host identity")
    collected={"clean":[],"diag":[]}
    for series,reps in (("clean",CLEAN_REPS),("diag",DIAG_REPS)):
        journal=os.path.join(out,series+"_order.txt")
        expected=[]
        with open(journal,encoding="utf-8") as f:
            lines=f.read().splitlines()
        need(len(lines)==reps,f"{series}: journal repeat count mismatch")
        for rep,line in enumerate(lines,1):
            fields=line.split()
            need(len(fields)==len(ARMS)+1 and fields[0]==str(rep),f"{series}: malformed journal line {rep}")
            order=order_for(rep)
            need(tuple(fields[1:])==order,f"{series}: ABBA order mismatch at rep {rep}")
            expected.extend((rep,arm) for arm in order)
        wanted={f"{series}_{scenario}_{arm}_rep{rep}.stdout" for rep,arm in expected}
        wanted_status={f"{series}_{scenario}_{arm}_rep{rep}.status" for rep,arm in expected}
        found={n for n in os.listdir(out) if n.startswith(series+"_") and n.endswith(".stdout")}
        need(found==wanted,f"{series}: output file set mismatch; missing={sorted(wanted-found)} extra={sorted(found-wanted)}")
        found_status={n for n in os.listdir(out) if n.startswith(series+"_") and n.endswith(".status")}
        need(found_status==wanted_status,f"{series}: status file set mismatch; missing={sorted(wanted_status-found_status)} extra={sorted(found_status-wanted_status)}")
        for rep,arm in expected:
            path=os.path.join(out,f"{series}_{scenario}_{arm}_rep{rep}.stdout")
            status_path=os.path.join(out,f"{series}_{scenario}_{arm}_rep{rep}.status")
            status_lines=[line for line in open(status_path,encoding="utf-8").read().splitlines() if line.strip()]
            need(len(status_lines)==1,f"{status_path}: expected exactly one non-empty status line")
            fields=status_lines[0].split()
            need(len(fields)==1,f"{status_path}: expected a single token")
            try: rc=int(fields[0],10)
            except ValueError: raise Fail(f"{status_path}: return code must be a single integer")
            need(rc==0,f"{status_path}: nonzero return code {rc}")
            text=open(path,encoding="utf-8").read()
            json_lines=[line for line in text.splitlines() if line.lstrip().startswith("{")]
            need(len(json_lines)==1,f"{path}: expected exactly one JSON line")
            row=inject_record(json_lines[0],rep,arm,host,path)
            need(row.get("scenario")==scenario,f"{path}: scenario mismatch")
            need(row.get("arm")==("sefer" if arm=="sefer_control" else arm),f"{path}: arm mismatch")
            collected[series].append(row)
    for series in ("clean","diag"):
        with open(os.path.join(out,series+".jsonl"),"w",encoding="utf-8",newline="\n") as f:
            for row in collected[series]: f.write(json.dumps(row,separators=(",",":"))+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--selftest",action="store_true")
    sub=p.add_subparsers(dest="cmd"); r=sub.add_parser("reduce")
    r.add_argument("--clean",required=True); r.add_argument("--diag",required=True); r.add_argument("--scenario",required=True); r.add_argument("--host-file",required=True)
    c=sub.add_parser("collect"); c.add_argument("scenario"); c.add_argument("out")
    a=p.parse_args()
    try:
        if a.selftest: selftest()
        elif a.cmd=="reduce": reduce(a.clean,a.diag,a.scenario,a.host_file)
        elif a.cmd=="collect": collect(a.scenario,a.out)
        else: p.error("use --selftest, collect, or reduce")
    except (Fail,OSError,ValueError,KeyError,TypeError) as e:
        print(f"FAIL: {e}",file=sys.stderr); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
