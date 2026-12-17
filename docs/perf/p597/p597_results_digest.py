#!/usr/bin/env python3
"""Strict standard-library P597 Stage-0 result digest."""
import argparse
import json
import math
import statistics
import sys
from pathlib import Path

SCENARIOS = ("grow64", "grow1k", "growmix", "regrow", "large", "wild", "phase")
COMPARATORS = ("x", "xa", "b2", "mi")
ARMS = ("b", "x", "xa", "b2", "mi")
CALL_SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase", "large")
# P371 slow-path guard (examples/g1_wild_judge/slow_path_diag.rs line 131:
# matches!(scenario, "grow64" | "growmix" | "regrow")) — grow1k is NOT subject
# to the old nonzero slow_find condition.
GROWTH_SCENARIOS = ("grow64", "growmix", "regrow")
# NEW P597 activation-oracle JSON schema emitted by examples/g1_wild_judge/p597_diag.rs;
# mirrors docs/perf/p597/p597_slot_tools.py (x=fd-b, xa=fd-a).
ORACLE_KEYS = ("cfg_active", "compiled_marker", "arm_identity", "scenario", "own_small_frees", "fd_frees", "own_small_free_share", "registry_magazine_pushes", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears", "slow_find_segment_calls", "magazine_cursor_events", "oracle_contract", "oracle_pass")
ORACLE_ARM_IDENTITY = {"x": "fd-b", "xa": "fd-a"}
FD_COUNTERS = ("fd_frees", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears")
# Curated per-arm Callgrind inventory labels (see p597_slot_tools.py; rows carry
# presence/reason; absent rows are nulls, never zero).
SEFER_LABELS = ("run_alloc", "run_free", "a_alloc", "a_dealloc", "flush_class_internal", "try_carve_batch", "refill_magazine_miss", "flush_run", "carve_block_with_refill", "alloc_small", "pop_free")
MI_LABELS = ("run_alloc", "run_free", "a_alloc", "a_dealloc", "mi_free", "mi_malloc_aligned")
PROFILE_LABELS = {"sefer": SEFER_LABELS, "sefer-fd": SEFER_LABELS, "mi": MI_LABELS}
CALL_SYMBOLS = PROFILE_LABELS
# Mandatory anchors: helper hard-fails if these are absent from the raw profile;
# the reducer additionally rejects such rows recorded as absent. For sefer-fd
# (FD-B) ONLY the four judge/dispatch anchors are mandatory: FD-B has no
# magazine (the free-direct own-free path removes the magazine store), so the
# three magazine anchors flush_class_internal / try_carve_batch /
# refill_magazine_miss are OPTIONAL there — a sefer-fd record with them recorded
# as "absent from profile" rows (with the FD-B no-magazine reason) passes, and a
# record with them present exact also passes. Arm "sefer" keeps all anchors
# mandatory: a mandatory anchor recorded absent is still rejected there.
MANDATORY = {"sefer": ("run_alloc", "run_free", "a_alloc", "a_dealloc", "flush_class_internal", "try_carve_batch", "refill_magazine_miss"),
             "sefer-fd": ("run_alloc", "run_free", "a_alloc", "a_dealloc"),
             "mi": ("run_alloc", "run_free", "a_alloc", "a_dealloc", "mi_free", "mi_malloc_aligned")}
ACTIVATION = ("fd_frees", "own_small_frees", "registry_magazine_pushes", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears", "own_small_free_share", "cfg_active", "compiled_marker")

class Invalid(ValueError): pass
T95_DF6 = 2.446912
MIB = 1024 * 1024

def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise Invalid("duplicate JSON key: " + k)
        d[k] = v
    return d

def load(s):
    try: return json.loads(s, object_pairs_hook=unique, parse_constant=lambda x: (_ for _ in ()).throw(Invalid("non-finite JSON: " + x)))
    except (json.JSONDecodeError, UnicodeError) as e: raise Invalid("invalid JSON: " + str(e))

def read_jsonl(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines or any(not x for x in lines): raise Invalid("empty/blank JSONL record")
    return [load(x) for x in lines]

def num(x, label, positive=True):
    if type(x) not in (int, float) or not math.isfinite(x) or (positive and x <= 0): raise Invalid("invalid " + label)
    return float(x)

def stats(treat, control):
    if len(treat) != 7 or len(control) != 7: raise Invalid("need seven paired rounds")
    logs = [math.log(num(t, "treatment") / num(c, "control")) for t, c in zip(treat, control)]
    m = statistics.mean(logs); h = T95_DF6 * statistics.stdev(logs) / math.sqrt(7)
    return {"round_ratios": [math.exp(x) for x in logs], "geomean": math.exp(m), "ci95_low": math.exp(m-h), "ci95_high": math.exp(m+h)}

def reduce_time(rows, oracle, prov):
    expected = len(SCENARIOS)*7*4*4
    if len(rows) != expected: raise Invalid(f"expected {expected} timed records, got {len(rows)}")
    idx = {}
    for r in rows:
        if type(r) is not dict: raise Invalid("timed record is not object")
        s,a,n,c,p = (r.get(k) for k in ("scenario","arm","round","comparator","block_position"))
        if s not in SCENARIOS or a not in ARMS or c not in COMPARATORS or type(n) is not int or n not in range(7) or type(p) is not int or p not in range(1,5): raise Invalid("invalid sample identity")
        if a != ("b" if p in (1,4) else c) or r.get("seed") != 1 or r.get("scale") != 1: raise Invalid("invalid ABBA order/seed/scale")
        key=(s,n,c,p)
        if key in idx: raise Invalid("duplicate sample")
        if not all(k in r for k in ("checksum","ns_per_op","peak_rss")): raise Invalid("missing sample field")
        if type(r["checksum"]) is not int: raise Invalid("checksum is not integer")
        num(r["ns_per_op"],"ns_per_op"); num(r["peak_rss"],"peak_rss")
        idx[key]=r
    if len(idx)!=expected: raise Invalid("missing sample")
    oi={}
    if len(oracle)!=len(SCENARIOS)*2: raise Invalid("expected oracle record for each scenario and cfg")
    for o in oracle:
        if type(o) is not dict or any(k not in o for k in ("scenario","arm","checksum",*ORACLE_KEYS)): raise Invalid("missing oracle field")
        s,a=o["scenario"],o["arm"]
        if s not in SCENARIOS or a not in ("x","xa") or (s,a) in oi: raise Invalid("invalid oracle identity")
        if type(o["checksum"]) is not int: raise Invalid("checksum is not integer")
        validate_oracle(o,a,s)
        oi[s,a]=o
    results=[]; b2_ok=0
    for s in SCENARIOS:
        checks=set(); rss={a:[] for a in ARMS}; pairs={c:{"t":[],"b":[]} for c in COMPARATORS}
        for n in range(7):
            for c in COMPARATORS:
                b=[idx[s,n,c,p] for p in range(1,5)]
                checks.update(x["checksum"] for x in b)
                pairs[c]["b"].append((num(b[0]["ns_per_op"],"ns")+num(b[3]["ns_per_op"],"ns"))/2)
                pairs[c]["t"].append((num(b[1]["ns_per_op"],"ns")+num(b[2]["ns_per_op"],"ns"))/2)
                for x in b: rss[x["arm"]].append(x["peak_rss"])
        if len(checks)!=1: raise Invalid("timed checksums disagree: "+s)
        chk=next(iter(checks))
        for a in ("x","xa"):
            if oi[s,a]["checksum"]!=chk: raise Invalid("oracle checksum mismatch: "+s+"/"+a)
        r={"scenario":s}
        for c in COMPARATORS: r[c+"_vs_b"]=stats(pairs[c]["t"],pairs[c]["b"])
        r["x_vs_mi"]=stats(pairs["x"]["t"],pairs["mi"]["t"])
        for a in ARMS: r[a+"_rss_median"]=statistics.median(rss[a])
        r["x_rss_ratio_vs_b"]=r["x_rss_median"]/r["b_rss_median"]; r["x_rss_delta_bytes_vs_b"]=r["x_rss_median"]-r["b_rss_median"]
        r["x_rss_delta_bytes_vs_mi"]=r["x_rss_median"]-r["mi_rss_median"]; r["x_rss_ratio_vs_mi"]=r["x_rss_median"]/r["mi_rss_median"]
        r["rss_dual_breach_vs_mi"]=r["x_rss_ratio_vs_mi"]>1.10 and r["x_rss_delta_bytes_vs_mi"]>64*MIB
        r["activation_oracle"]={a:oi[s,a] for a in ("x","xa")}
        if r["b2_vs_b"]["ci95_low"]<=1<=r["b2_vs_b"]["ci95_high"]: b2_ok+=1
        results.append(r)
    if b2_ok<6: raise Invalid("b2/b interval includes 1 in fewer than 6 scenarios")
    cand=all(r["x_vs_b"]["ci95_high"]<=1.01 and r["x_rss_ratio_vs_b"]<=1.02 and not r["rss_dual_breach_vs_mi"] for r in results) and any(r["x_vs_b"]["ci95_high"]<1 for r in results if r["scenario"] in ("grow64","growmix","regrow"))
    trade=any(r["x_vs_b"]["ci95_high"]<1 for r in results) and any(r["x_vs_b"]["ci95_low"]>1 for r in results)
    return {"protocol":"P597-time-rss","provenance":prov,"results":results,"b2_control_scenarios_containing_one":b2_ok,"candidate_for_production":cand,"opt_in_tradeoff":trade,"no_go":not any(r["x_vs_b"]["ci95_high"]<1 for r in results),"x_vs_mi_g1_upper_bound_le_1_10_by_scenario":{r["scenario"]:r["x_vs_mi"]["ci95_high"]<=1.10 for r in results}}

def validate_oracle(o, arm, scenario):
    """Validate the NEW p597_diag.rs oracle schema (shared with the helper)."""
    if any(k not in o for k in ORACLE_KEYS): raise Invalid("missing oracle field")
    if o["cfg_active"] is not True or o["compiled_marker"] is not True or o["oracle_pass"] is not True: raise Invalid("cfg/oracle marker absent")
    if o["arm_identity"] != ORACLE_ARM_IDENTITY[arm]: raise Invalid("oracle arm_identity mismatch: " + str(o["arm_identity"]))
    if o["scenario"] != scenario: raise Invalid("oracle scenario mismatch")
    own = o["own_small_frees"]
    if type(own) is not int or own <= 0: raise Invalid("invalid own_small_frees denominator")
    for k in FD_COUNTERS:
        if type(o[k]) is not int or o[k] < 0: raise Invalid("invalid counter " + k)
    if o["registry_magazine_pushes"] != 0: raise Invalid("registry magazine pushes nonzero")
    if o["fd_frees"] > own: raise Invalid("fd_frees exceeds own_small_frees denominator")
    share = o["own_small_free_share"]
    num(share, "own_small_free_share", False)
    if abs(share - o["fd_frees"] / own) > 1e-9: raise Invalid("own_small_free_share inconsistent with fd_frees/own_small_frees")
    if o["fd_frees"] / own < .99 or share < .99: raise Invalid("FD own-small free share below .99")
    slow = o["slow_find_segment_calls"]
    if slow is not None and (type(slow) is not int or slow < 0): raise Invalid("invalid slow_find_segment_calls")
    if scenario in GROWTH_SCENARIOS and (slow is None or slow <= 0): raise Invalid("growth scenario requires slow_find_segment_calls > 0")
    cur = o["magazine_cursor_events"]
    if cur is not None and (type(cur) is not int or cur < 0): raise Invalid("invalid magazine_cursor_events")
    if arm == "x":
        if o["fd_pending_hits"] + o["fd_scalar_allocs"] <= 0: raise Invalid("fd-b requires fd_pending_hits + fd_scalar_allocs > 0")
    else:
        if cur is None or cur <= 0: raise Invalid("fd-a requires magazine_cursor_events > 0")
    if not isinstance(o["oracle_contract"], str) or not o["oracle_contract"]: raise Invalid("oracle_contract text absent")

ROW_KEYS = {"label", "symbol", "presence", "self_ir", "inclusive_ir", "calls", "reason"}

def check_profile_row(row, arm):
    if type(row) is not dict or set(row) != ROW_KEYS: raise Invalid("profile row schema invalid")
    label, sym, presence = row["label"], row["symbol"], row["presence"]
    if label not in PROFILE_LABELS[arm]: raise Invalid("unexpected profile label " + str(label))
    if presence == "exact":
        if not isinstance(sym, str) or not sym: raise Invalid("exact row lacks emitted symbol: " + str(label))
        for k in ("self_ir", "inclusive_ir", "calls"):
            if type(row[k]) is not int or row[k] < 0: raise Invalid("exact row " + str(label) + " has invalid " + k)
        if row["self_ir"] > row["inclusive_ir"]: raise Invalid("self Ir exceeds inclusive Ir: " + str(label))
        if row["reason"] is not None: raise Invalid("exact row carries a reason: " + str(label))
    elif presence == "absent from profile":
        if label in MANDATORY[arm]: raise Invalid("mandatory anchor recorded as absent: " + str(label))
        if sym is not None or row["self_ir"] is not None or row["inclusive_ir"] is not None or row["calls"] is not None:
            raise Invalid("absent row must be all null: " + str(label))
        if not isinstance(row["reason"], str) or not row["reason"]: raise Invalid("absent row lacks reason: " + str(label))
    else:
        raise Invalid("invalid profile presence: " + str(presence))

def reduce_call(rows, prov):
    expected={(s,a,scale,cache) for s in CALL_SCENARIOS for scale in ((.125,1) if s in ("grow64","growmix") else (.125,)) for a in CALL_SYMBOLS for cache in ((False,True) if s in ("wild","phase") else (False,))}
    seen=set()
    groups={}
    for r in rows:
        if type(r) is not dict or set(r)!={"scenario","arm","scale","cache_sim","checksum","total_ir","ops","ir_per_op","rows"}: raise Invalid("callgrind record schema invalid")
        key=(r["scenario"],r["arm"],r["scale"],r["cache_sim"])
        if key not in expected or key in seen: raise Invalid("unexpected/duplicate Callgrind profile")
        a=r["arm"]
        if type(r["checksum"]) is not int: raise Invalid("Callgrind checksum is not integer")
        if type(r["total_ir"]) is not int or r["total_ir"]<=0: raise Invalid("invalid program total Ir")
        if type(r["ops"]) is not int or r["ops"]<=0: raise Invalid("invalid ops")
        irpo=r["ir_per_op"]
        if type(irpo) not in (int,float) or not math.isfinite(irpo) or irpo<=0 or abs(irpo-r["total_ir"]/r["ops"])>1e-9*r["total_ir"]/r["ops"]: raise Invalid("ir_per_op inconsistent with total_ir/ops")
        if type(r["rows"]) is not list or [x.get("label") for x in r["rows"]]!=list(PROFILE_LABELS[a]): raise Invalid("profile rows missing/misordered for arm "+a)
        for row in r["rows"]: check_profile_row(row,a)
        seen.add(key)
        groups.setdefault((r["scenario"],r["scale"],r["cache_sim"]),{})[a]=r["checksum"]
    if seen!=expected: raise Invalid("incomplete Callgrind matrix")
    for key,checksums in groups.items():
        if set(checksums)!=set(CALL_SYMBOLS) or len(set(checksums.values()))!=1: raise Invalid("Callgrind arm checksum mismatch: "+str(key))
    return {"protocol":"P597-callgrind","provenance":prov,"records":rows,"note":"Whole-run Ir totals from RAW Callgrind .out profiles (P590 reference semantics); curated inventory with exact and absent-from-profile rows; not time."}

def selftest():
    prov={"clean":True,"commit":"synthetic","tree":"synthetic"}

    def fixture(x_factors=None, x_rss=MIB, mi_rss=MIB, oracle_changes=None):
        x_factors=x_factors or {s:1.0 for s in SCENARIOS}
        rows=[]; oracle=[]
        for s in SCENARIOS:
            for n in range(7):
                for c in COMPARATORS:
                    for p in range(1,5):
                        arm="b" if p in (1,4) else c
                        factor=x_factors[s] if arm=="x" else 1.0
                        rows.append({"scenario":s,"arm":arm,"round":n,"comparator":c,"block_position":p,"seed":1,"scale":1,"ns_per_op":100*factor,"peak_rss":x_rss if arm=="x" else mi_rss if arm=="mi" else MIB,"checksum":5})
            for a in ("x","xa"):
                o={"scenario":s,"arm":a,"checksum":5,"cfg_active":True,"compiled_marker":True,"oracle_pass":True,
                   "arm_identity":"fd-b" if a=="x" else "fd-a","own_small_frees":100,"fd_frees":99,
                   "own_small_free_share":.99,"registry_magazine_pushes":0,"fd_links":20,"fd_pending_hits":2,
                   "fd_scalar_allocs":3,"directory_sets":1,"directory_clears":1,
                   "slow_find_segment_calls":7,"magazine_cursor_events":0 if a=="x" else 5,
                   "oracle_contract":"synthetic selftest contract text"}
                if oracle_changes and (s,a) in oracle_changes: oracle_changes[s,a](o)
                oracle.append(o)
        return rows,oracle

    rows,oracle=fixture()
    result=reduce_time(rows,oracle,prov)
    assert result["b2_control_scenarios_containing_one"]==7
    for r in result["results"]:
        for c in COMPARATORS:
            stat=r[c+"_vs_b"]
            assert len(stat["round_ratios"])==7
            assert all(math.isclose(v,1.0,rel_tol=1e-12,abs_tol=1e-12) for v in stat["round_ratios"])
            for key in ("geomean","ci95_low","ci95_high"):
                assert math.isclose(stat[key],1.0,rel_tol=1e-12,abs_tol=1e-12)
        for key in ("round_ratios","geomean","ci95_low","ci95_high"):
            if key=="round_ratios":
                assert all(math.isclose(v,1.0,rel_tol=1e-12,abs_tol=1e-12) for v in r["x_vs_mi"][key])
            else: assert math.isclose(r["x_vs_mi"][key],1.0,rel_tol=1e-12,abs_tol=1e-12)
        assert math.isclose(r["x_rss_ratio_vs_b"],1.0) and math.isclose(r["x_rss_delta_bytes_vs_b"],0.0)
        assert math.isclose(r["x_rss_delta_bytes_vs_mi"],0.0) and math.isclose(r["x_rss_ratio_vs_mi"],1.0)
        assert r["rss_dual_breach_vs_mi"] is False

    # Non-unit direct pairs exercise geometric mean and Student-t interval arithmetic.
    factors={s:1.1 for s in SCENARIOS}; rows2,oracle2=fixture(factors)
    got=reduce_time(rows2,oracle2,prov)["results"][0]["x_vs_b"]
    assert all(math.isclose(v,1.1,rel_tol=1e-12) for v in got["round_ratios"])
    assert math.isclose(got["geomean"],1.1,rel_tol=1e-12)
    assert math.isclose(got["ci95_low"],1.1,rel_tol=1e-12) and math.isclose(got["ci95_high"],1.1,rel_tol=1e-12)
    assert math.isclose(stats([110]*7,[100]*7)["geomean"],1.1,rel_tol=1e-12)

    def rejects_time(rs,os, message):
        try: reduce_time(rs,os,prov)
        except Invalid: return
        raise AssertionError(message)
    bad=[dict(x) for x in rows]; bad[0]["block_position"]=2
    rejects_time(bad,oracle,"wrong ABBA position accepted")
    bad=[dict(x) for x in rows]; bad[0]["arm"]="x"
    rejects_time(bad,oracle,"wrong ABBA arm identity accepted")
    bad=[dict(x) for x in rows]; bad[0]["checksum"]=6
    rejects_time(bad,oracle,"timed checksum mismatch accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["checksum"]=6
    rejects_time(rows,bad_oracle,"oracle checksum mismatch accepted")
    for key,value in (("fd_frees",98),("own_small_free_share",.989),("registry_magazine_pushes",1)):
        bad_oracle=[dict(x) for x in oracle]; bad_oracle[0][key]=value
        rejects_time(rows,bad_oracle,"invalid activation accepted: "+key)
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[1]["arm"]="x"
    rejects_time(rows,bad_oracle,"duplicate oracle identity accepted")
    # Arm identity contract: x=fd-b, xa=fd-a.
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["arm_identity"]="fd-a"
    rejects_time(rows,bad_oracle,"wrong arm_identity accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["scenario"]="grow1k"
    rejects_time(rows,bad_oracle,"oracle scenario mismatch accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["oracle_pass"]=False
    rejects_time(rows,bad_oracle,"oracle_pass false accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["own_small_free_share"]=.9905
    rejects_time(rows,bad_oracle,"share inconsistent with fd_frees/own_small_frees accepted")
    # FD-B (x) with ZERO magazine cursor events is ACCEPTED: fixture carries 0.
    x_rows=[o for o in oracle if o["arm"]=="x"]
    assert all(o["magazine_cursor_events"]==0 for o in x_rows)
    reduce_time(rows,oracle,prov)
    # FD-B rejected when the direct activation/path counters are both zero.
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["fd_pending_hits"]=0; bad_oracle[0]["fd_scalar_allocs"]=0
    rejects_time(rows,bad_oracle,"fd-b with zero pending+scalar path counters accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["fd_frees"]=0
    rejects_time(rows,bad_oracle,"fd-b with zero direct frees accepted")
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[0]["own_small_frees"]=0
    rejects_time(rows,bad_oracle,"zero own-small-free denominator accepted")
    # FD-A (xa) requires magazine_cursor_events > 0.
    for cursor in (0,None):
        bad_oracle=[dict(x) for x in oracle]; bad_oracle[1]["magazine_cursor_events"]=cursor
        rejects_time(rows,bad_oracle,"fd-a without magazine cursor events accepted: "+repr(cursor))
    bad_oracle=[dict(x) for x in oracle]; bad_oracle[1]["magazine_cursor_events"]=-1
    rejects_time(rows,bad_oracle,"negative magazine_cursor_events accepted")
    # Guarded growth scenarios (grow64/growmix/regrow, per the preserved P371
    # slow-path guard in slow_path_diag.rs) keep the slow-find guard (both arms).
    for arm_i in (0, 1):
        for slow in (0, None):
            bad_oracle=[dict(x) for x in oracle]
            bad_oracle[[i for i,o in enumerate(bad_oracle) if o["scenario"]=="grow64" and o["arm"]==("x" if arm_i==0 else "xa")][0]]["slow_find_segment_calls"]=slow
            rejects_time(rows,bad_oracle,"guarded growth scenario without slow_find_segment_calls accepted: "+repr(slow))
    # grow1k is NOT P371-guarded: null/zero slow_find_segment_calls is accepted.
    for slow in (0, None):
        ok_grow1k=[dict(x) for x in oracle]
        for o in ok_grow1k:
            if o["scenario"]=="grow1k": o["slow_find_segment_calls"]=slow
        reduce_time(rows,ok_grow1k,prov)
    # Non-growth scenarios have no slow-find requirement (None accepted).
    ok_oracle=[dict(x) for x in oracle]
    for o in ok_oracle:
        if o["scenario"] in ("large","wild","phase"): o["slow_find_segment_calls"]=None
    reduce_time(rows,ok_oracle,prov)

    # Decision classes: candidate, opt-in tradeoff, and no-go.
    improved={s:.98 for s in SCENARIOS}
    assert reduce_time(*fixture(improved),prov)["candidate_for_production"] is True
    mixed={s:(.98 if s in ("grow64","growmix") else 1.02) for s in SCENARIOS}
    mixed_result=reduce_time(*fixture(mixed),prov)
    assert mixed_result["opt_in_tradeoff"] is True and mixed_result["candidate_for_production"] is False
    losing={s:1.02 for s in SCENARIOS}
    losing_result=reduce_time(*fixture(losing),prov)
    assert losing_result["no_go"] is True

    # Both RSS dual-breach thresholds are strict: equality at either boundary is not a breach.
    rs,os=fixture(x_rss=65*MIB)
    assert reduce_time(rs,os,prov)["results"][0]["rss_dual_breach_vs_mi"] is False
    rs,os=fixture(x_rss=704*MIB,mi_rss=640*MIB)
    assert reduce_time(rs,os,prov)["results"][0]["rss_dual_breach_vs_mi"] is False
    rs,os=fixture(x_rss=704*MIB+1,mi_rss=640*MIB)
    assert reduce_time(rs,os,prov)["results"][0]["rss_dual_breach_vs_mi"] is True

    def synth_rows(a):
        out=[]
        for lab in PROFILE_LABELS[a]:
            if lab in ("flush_run","carve_block_with_refill","alloc_small","pop_free"):
                out.append({"label":lab,"symbol":None,"presence":"absent from profile","self_ir":None,"inclusive_ir":None,"calls":None,"reason":"synthetic selftest absence reason"})
            else:
                out.append({"label":lab,"symbol":"synthetic::"+lab,"presence":"exact","self_ir":3,"inclusive_ir":4,"calls":2,"reason":None})
        return out
    call=[{"scenario":s,"arm":a,"scale":z,"cache_sim":c,"checksum":5,"total_ir":9,"ops":3,"ir_per_op":3.0,"rows":synth_rows(a)} for s in CALL_SCENARIOS for z in ((.125,1) if s in ("grow64","growmix") else (.125,)) for a in CALL_SYMBOLS for c in ((False,True) if s in ("wild","phase") else (False,))]
    reduce_call(call,prov)
    broken=[dict(x) for x in call]; broken[0]={**broken[0],"rows":[]}
    try: reduce_call(broken,prov)
    except Invalid: pass
    else: raise AssertionError("missing Callgrind profile rows accepted")
    broken=[dict(x) for x in call]; broken[0]={**broken[0],"total_ir":10}
    try: reduce_call(broken,prov)
    except Invalid: pass
    else: raise AssertionError("inconsistent ir_per_op accepted")
    broken=[dict(x) for x in call]
    broken[0]={**broken[0],"rows":[{**row,"self_ir":None,"inclusive_ir":None,"calls":None,"symbol":None,"presence":"absent from profile","reason":"x"} if row["label"]=="a_alloc" else row for row in broken[0]["rows"]]}
    try: reduce_call(broken,prov)
    except Invalid: pass
    else: raise AssertionError("mandatory anchor recorded as absent accepted")
    absent_ok=[dict(x) for x in call]
    absent_ok[0]={**absent_ok[0],"rows":[{**row,"self_ir":None,"inclusive_ir":None,"calls":None,"symbol":None,"presence":"absent from profile","reason":"synthetic"} if row["label"]=="pop_free" else row for row in absent_ok[0]["rows"]]}
    try: reduce_call(absent_ok,prov)
    except Invalid: raise AssertionError("absent pop_free row rejected (should be accepted exactly)")
    # FD-B (sefer-fd) magazine anchors are OPTIONAL: absent-from-profile rows
    # with the FD-B no-magazine reason pass the reducer; arm sefer unchanged.
    fd_absent=[dict(x) for x in call]
    for rec in fd_absent:
        if rec["arm"]=="sefer-fd":
            rec["rows"]=[{**row,"symbol":None,"self_ir":None,"inclusive_ir":None,"calls":None,"presence":"absent from profile","reason":"FD-B has no magazine: the free-direct own-free path removes the magazine store"} if row["label"] in ("flush_class_internal","try_carve_batch","refill_magazine_miss") else row for row in rec["rows"]]
            break
    reduce_call(fd_absent,prov)
    broken=[dict(x) for x in call]; broken[1]={**broken[1],"checksum":6}
    try: reduce_call(broken,prov)
    except Invalid: pass
    else: raise AssertionError("Callgrind arm checksum mismatch accepted")
    print("P597 selftest: ok")

def main():
    p=argparse.ArgumentParser(); p.add_argument("--selftest",action="store_true"); sub=p.add_subparsers(dest="cmd")
    for name in ("time","callgrind"):
        q=sub.add_parser(name); q.add_argument("--input",required=True); q.add_argument("--provenance",required=True); q.add_argument("--out",required=True)
        if name=="time": q.add_argument("--oracle",required=True)
    a=p.parse_args()
    try:
        if a.selftest and a.cmd is None: selftest(); return 0
        if a.selftest or a.cmd is None: raise Invalid("use --selftest alone or choose a digest command")
        prov=load(Path(a.provenance).read_text(encoding="utf-8"))
        if type(prov) is not dict or prov.get("clean") is not True or any(not isinstance(prov.get(k),str) or not prov[k] for k in ("commit","tree")): raise Invalid("invalid provenance")
        rows=read_jsonl(a.input); result=reduce_time(rows,read_jsonl(a.oracle),prov) if a.cmd=="time" else reduce_call(rows,prov)
        Path(a.out).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8"); return 0
    except (Invalid,OSError,TypeError,KeyError) as e: print("P597 digest: "+str(e),file=sys.stderr); return 2

if __name__=="__main__": sys.exit(main())
