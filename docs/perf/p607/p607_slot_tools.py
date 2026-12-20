#!/usr/bin/env python3
"""P607 slot strict manual-slot tooling — P606 slot-1 machinery REUSED BY
IMPORT (design docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md §9: the
P606 slot-1 machinery unchanged except arm lists).

Origin and reuse discipline: this module imports `p601_slot_tools`
(docs/perf/p601 placed on sys.path) and re-uses its machinery verbatim —
ABBA order (`order_for`), strict collect (`collect`), series validation
(`check_series`, `validate_clean`), paired statistics (`stats`), retention
oracle (`retention_status`), journal emission (`journal`), fixture writer
model. The P606 frozen rule FUNCTIONS are re-used from p606_digest_rules
via p607_digest_rules (single threshold implementation). The adapted
validator/reducer copies below follow the P606 slot-1 diffs exactly, with
the P607 arm tables:

 1. Arm list (module constant override on the p601 module): design §7 arms
    `sefer, sefer_control, p606_u256k, mi, p607_b1g, p607_b512m,
    p607_b256m, p607_h512m, p607_thp_cap, p607_b1g_cap` — 10 arms. The
    P606 list's `sefer_stack_b` is NOT a P607 base judge (design §1.3).
 2. Arm-class tables: NO stack arms (STACK_ARMS empty — the P607 design
    carries no p600_stack field anywhere); THP arms are `p606_u256k` plus
    the six p607 arms (all u256k-derived, minimum 256 KiB); CACHE_ARMS are
    the two baseline sefer arms exactly as in P606 (p606_u256k and the
    p607 arms carry no external `large_cache_config` readback — the
    budget/headroom/THP-cap config is verified judge-internally,
    thp::config_json thp_die exit 2 BEFORE any record is written;
    CONFIRMED DEVIATION carried over from P606 diff 3b: enabled.rs is
    frozen with a hardcoded thp_config emission list that excludes the
    p606_*/p607_* arms).
 3. THP readback per arm: same thin adapted validate_thp as P606 — every
    P607 THP arm must carry NO `thp_config` AT ALL (fail closed on a
    PRESENT field); the expected per-arm minimum is 256 KiB everywhere.
 4. Reducer: thin adapted copy of the P606 reduce — identical control
    window, dense parity/win verdicts, guard verdicts and memory dual
    rule; verdict strings come from the frozen p607_digest_rules (§8(d)
    P607 outcome table; the "no effect" outcome is decided against the
    re-run `p606_u256k` parity interval from the SAME slot's data).
 5. Fixtures/synthetic records: p601.synthetic_record wrapped to strip the
    THP/stack keys the P607 real form must not carry (P606 errata E5/E8).

The tool never executes the judge. Everything fails closed BEFORE any
judge/price output, exactly as P601/P606 do.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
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
import p607_digest_rules as rules  # noqa: E402

# --- diff 1/2: arm list and arm-class table overrides ----------------------
P601_NATIVE_ARMS = p601.ARMS
ARMS = rules.ARMS
SCENARIOS = p601.SCENARIOS
CLEAN_REPS, DIAG_REPS = p601.CLEAN_REPS, p601.DIAG_REPS
GIB = p601.GIB
STACK_ARMS = set()
NEW_ARMS = set(rules.NEW_ARMS)
# Every u256k-derived arm (re-run p606_u256k included) is a THP arm with
# the 256 KiB minimum; none carries an external thp_config readback.
THP_ARMS = {"p606_u256k", *NEW_ARMS}
CACHE_ARMS = {"sefer", "sefer_control"}
CACHE2G_ARMS = set()
P601_CACHE_ARMS = set()
TREATMENT_ARMS = rules.TREATMENT_ARMS
P429_EXPECTED = {"sefer": (False, False), "sefer_control": (False, False),
                 "p606_u256k": (False, False), "p607_b1g": (False, False),
                 "p607_b512m": (False, False), "p607_b256m": (False, False),
                 "p607_h512m": (False, False), "p607_thp_cap": (False, False),
                 "p607_b1g_cap": (False, False)}
# Design §6.2/§7: every u256k-derived arm keeps the 256 KiB THP minimum.
THP_MIN_BYTES = {a: 256 << 10 for a in THP_ARMS}

p601.ARMS = ARMS
p601.STACK_ARMS = STACK_ARMS
p601.THP_ARMS = THP_ARMS
p601.CACHE_ARMS = CACHE_ARMS
p601.CACHE2G_ARMS = CACHE2G_ARMS
p601.P601_CACHE_ARMS = P601_CACHE_ARMS
p601.P429_EXPECTED = P429_EXPECTED
p601.TREATMENT_ARMS = TREATMENT_ARMS


# --- diff 3: per-arm THP expected tuple + thin adapted validate_thp --------
_P601_EXPECTED_THP = p601.expected_thp


def expected_thp(arm=None):
    """P607 THP tuple: the P601 THP2 shape {mode, min_bytes, budget_bytes,
    gradient} with the CAUTIOUS gradient Debug string and the u256k 256 KiB
    minimum on every u256k-derived arm (design §7). The extent lever is NOT
    serialized (the P606 diff-3b reported gap carries forward) — the
    readback proves the minimum, never the extent."""
    q = _P601_EXPECTED_THP()
    return {**q, "min_bytes": THP_MIN_BYTES[arm]} if arm in THP_MIN_BYTES else q


def validate_thp(rec, arm, what):
    """Thin adapted copy of p606_s1_tools.validate_thp: EVERY P607 THP arm
    (p606_u256k re-run and the six p607_*) carries NO `thp_config` AT ALL —
    a present thp_config is UNEXPECTED (fail closed): the frozen enabled.rs
    emission list excludes the p606_*/p607_* arms, so no external readback
    can exist; the requested tuple is verified judge-internally
    (thp::config_json / thp_die, exit 2, before any record is written).
    Legacy arms keep the strict P601 requirement unchanged."""
    if arm in THP_ARMS:
        need("thp_config" not in rec,
             f"{what}: unexpected thp_config (P607 real form: enabled.rs frozen "
             "emission list excludes p606_*/p607_*; THP config is verified "
             "judge-internally)")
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
    """Thin adapted copy of p606_s1_tools.validate_diag (STACK_ARMS empty
    for P607). Verbatim P606 diffs: a u256k-derived arm carries NO
    `p600_stack` and NO `thp_config`; the root `thp_advised_bytes_delta` is
    OPTIONAL for those arms (frozen emission list) and, when present,
    strictly integer-validated; in `phase` a u256k-derived advice value is
    DESCRIPTIVE ONLY (no ==0 gate — the P606 E7 fix applies to every arm
    whose THP minimum is lowered). Legacy arms (sefer, sefer_control, mi)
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
        raise Fail(f"{what}: unexpected p600_stack (P607 arm: real records carry "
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
        thp = validate_thp(rec, arm, what)  # None for u256k-derived arms
    elif "thp_config" in rec:
        raise Fail(f"{what}: unexpected thp_config")
    if thp is not None or "thp_advised_bytes_delta" in rec:
        advice = p601.integer(rec.get("thp_advised_bytes_delta"),
                              f"{what}.thp_advised_bytes_delta")
    else:
        advice = None   # u256k-derived real form: root THP delta is optional
    if thp is not None:
        need(advice == thp["advised_bytes_delta"], f"{what}: THP advice delta mismatch")
    if scenario == "phase":
        if advice is not None and arm not in THP_ARMS:
            need(advice == 0, f"{what}: phase THP advice must be zero for legacy arms")
        # u256k-derived arms in phase: recorded DESCRIPTIVELY; no ==0 gate
        # (the P606 E7 fix applies — these arms lower the THP minimum).
    elif thp is not None:
        need(advice > 0, f"{what}: {arm} needs positive THP advice in {scenario}")


p601.validate_diag = validate_diag   # adapted copy; validate_clean unchanged


# --- diff 5: P607 synthetic record + fixture writer ------------------------
def synthetic_record(scenario, label, seed, diag):
    """p601_slot_tools.synthetic_record wrapped with the P607 REAL-FORM fix:
    a u256k-derived arm carries NO `p600_stack` and NO `thp_config` (the
    frozen enabled.rs emission list; judge-internal config verification), so
    both keys are REMOVED — the synthetic shape equals the real P606/P607
    form. The baseline sefer arms keep the P601 shape verbatim."""
    r = p601.synthetic_record(scenario, label, seed, diag)
    if label in THP_ARMS:
        r.pop("p600_stack", None)
        r.pop("thp_config", None)
    return r


def _write_fixtures(root, scenario):
    """Clone of p601_slot_tools._write_fixtures using the P607 record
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


# --- diff 4: P607 reducer (thin adapted copy of the P606 reduce) -----------
def reduce(clean_path, diag_path, scenario, host_path):
    """Thin adapted copy of p606_s1_tools.reduce. Verbatim: validation
    order (all fail-closed checks BEFORE any judge/price output), control
    anchor gating, dense parity/win lines, guard lines, memory dual rule.
    Diffs: the P607 arm list; decision strings come from the frozen
    p607_digest_rules §8(d) table; the "no effect" outcome gets the re-run
    `p606_u256k` parity interval from the SAME slot's clean data."""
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
        else:
            pf, px = P429_EXPECTED[arm]
            entry = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px,
                     "thp_min_256k": arm in THP_ARMS}
            if arm in rules.ARM_KNOBS:
                k = rules.ARM_KNOBS[arm]
                entry["requested_budget_bytes"] = k["budget_bytes"]
                entry["requested_headroom_bytes"] = k["headroom_bytes"]
                entry["requested_thp_advised_cap_bytes"] = k["huge_page_budget_bytes"]
                entry["resolved_config_oracle"] = "judge-internal (thp::config_json, exit 2 fail-closed)"
            act_summary[arm] = entry
    print("activation oracles: " + json.dumps(act_summary, sort_keys=True))
    scontrol = p601.stats(times[rules.CONTROL_ARM], times[rules.BASE_ARM], "sefer_control/sefer")
    trusted = rules.control_ok(scontrol["ci_lo"], scontrol["ci_hi"])
    print(f"control CI=[{scontrol['ci_lo']:.6f},{scontrol['ci_hi']:.6f}] in [0.98,1.02]: "
          f"{'PASS' if trusted else 'timing UNKNOWN'}")
    rerun_parity = p601.stats(times[rules.RERUN_ARM], times[rules.REFERENCE_ARM],
                              f"{rules.RERUN_ARM}/mi")
    rerun_lo, rerun_hi = rerun_parity["ci_lo"], rerun_parity["ci_hi"]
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
            print(f"decision[{arm}]: "
                  f"{rules.time_decision(arm, parity_hi[arm], win_hi[arm], breach, True, rerun_lo, rerun_hi)}")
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


# --- slot yml contract check (the P454 line-based parse discipline) --------
def check_slot_yml_contract(slot_path=None):
    """Fail-closed line-based contract check of `p607_slot.yml` adjacent to
    `__file__` (or `slot_path`): docs-tree-only manual slot —
    `workflow_dispatch` trigger with NO push/pull_request trigger and NO
    `.github/` path; ONE journal `--arms` line listing EXACTLY the frozen
    rules.ARMS; the journal/collect/reduce steps invoke p607_slot_tools.py;
    the launches carry the WJ_P607_LABEL marker; the artifact name names the
    slot. Missing/duplicate/extra contract entries fail closed."""
    path = pathlib.Path(slot_path or os.path.join(HERE, "p607_slot.yml"))
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Fail(f"slot yml contract: cannot read {path}: {exc}")
    if "\r" in text:
        raise Fail("slot yml contract: CR bytes in p607_slot.yml")
    lines = text.splitlines()
    need("name: p607" in text, "slot yml: workflow name must start with p607")
    # Inspect ONLY the YAML `on:` block (line-scoped, so header comments
    # mentioning the words push/pull_request cannot trip the check).
    on_i = next(i for i, l in enumerate(lines) if l.rstrip() == "on:")
    jobs_i = next(i for i, l in enumerate(lines) if l.startswith("jobs:"))
    trigger_lines = chr(10).join(lines[on_i:jobs_i])
    need("workflow_dispatch:" in trigger_lines and "pull_request" not in trigger_lines
         and "\n  push:" not in trigger_lines,
         "slot yml: workflow_dispatch must be the only trigger (docs tree only)")
    need(".github/" not in chr(10).join(l for l in lines if not l.lstrip().startswith("#")),
         "slot yml: must not reference .github/ paths")
    arms_lines = [l.strip() for l in lines if "--arms" in l]
    need(len(arms_lines) == 1, f"slot yml: expected exactly one --arms line, got {len(arms_lines)}")
    want = ",".join(rules.ARMS)
    after = arms_lines[0].split("--arms", 1)[1].strip()
    got = after[1:] if after.startswith('"') else after
    got = got.split('"', 1)[0] if after.startswith('"') else got.split()[0]
    need(got == want, f"slot yml: --arms line {got!r} != frozen {want!r}")
    for step in ("journal", "collect", "reduce"):
        need(any(f"p607_slot_tools.py {step}" in l for l in lines),
             f"slot yml: missing p607_slot_tools.py {step} invocation")
    need("p607_slot_tools.py --selftest" in text,
         "slot yml: missing p607_slot_tools.py --selftest step")
    need("docs/perf/p606/" not in text and "docs/perf/p608/" not in text
         and "docs/perf/p454/" not in text,
         "slot yml: must not invoke frozen P606/P608/P454 package scripts")
    need(sum(1 for l in lines if "WJ_P607_LABEL" in l) >= 2,
         "slot yml: launches must carry the WJ_P607_LABEL marker (clean + diag)")
    need(any("name: p607-slot-" in l for l in lines),
         "slot yml: artifact name must start with p607-slot-")
    for feature in ("production", "internals", "large-dense-levers"):
        need(feature in text, f"slot yml: clean/diag build must enable {feature}")
    need("bench-internals" in text and "alloc-decommit" in text,
         "slot yml: diag build must enable bench-internals + alloc-decommit")
    print("p607_slot.yml contract: PASS (10-arm frozen --arms line, docs-tree-only "
          "manual slot, p607_slot_tools.py invocations, WJ_P607_LABEL marker)")


# --- manifest ---------------------------------------------------------------
def manifest(out_dir):
    """Write manifest.json for a collected run directory: per-file bytes +
    sha256 + identity. Fail-closed input for the results digest (the parent
    task archives this manifest alongside the raw records)."""
    root = pathlib.Path(out_dir)
    entries = []
    for p in sorted(root.iterdir()):
        if p.is_file():
            blob = p.read_bytes()
            entries.append({"file": p.name, "bytes": len(blob),
                            "sha256": hashlib.sha256(blob).hexdigest()})
    doc = {"slot": "p607", "arms": list(rules.ARMS), "files": entries}
    (root / "manifest.json").write_text(
        json.dumps(doc, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"manifest: wrote {len(entries)} entries to {root / 'manifest.json'}")


# --- selftest ---------------------------------------------------------------
def selftest():
    need(len(ARMS) == 10 and len(set(ARMS)) == 10, "arm count")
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
    # Frozen thresholds appear verbatim in the rule constants (REUSED from
    # the frozen p606_digest_rules — drift fails here, not at dispatch).
    need(rules.PARITY_UPPER_MAX == 1.10 and rules.WIN_UPPER_MAX == 0.95
         and rules.GUARD_UPPER_MAX == 1.00 and rules.CONTROL_WINDOW == (0.98, 1.02)
         and rules.MEM_RATIO_MAX == 1.10 and rules.MEM_DELTA_MAX_BYTES == 64 * 1048576,
         "frozen threshold constants drifted")
    need(rules.ARMS == ARMS and rules.RERUN_ARM == "p606_u256k"
         and rules.NEW_ARMS == ("p607_b1g", "p607_b512m", "p607_b256m",
                                "p607_h512m", "p607_thp_cap", "p607_b1g_cap"),
         "frozen P607 arm list drifted")
    need(set(rules.ARM_KNOBS) == set(rules.NEW_ARMS)
         and rules.ARM_KNOBS["p607_b1g"]["budget_bytes"] == 1 << 30
         and rules.ARM_KNOBS["p607_b512m"]["budget_bytes"] == 512 << 20
         and rules.ARM_KNOBS["p607_b256m"]["budget_bytes"] == 256 << 20
         and rules.ARM_KNOBS["p607_h512m"]["headroom_bytes"] == 512 << 20
         and rules.ARM_KNOBS["p607_thp_cap"]["huge_page_budget_bytes"] == 1 << 30
         and rules.ARM_KNOBS["p607_b1g_cap"] == {"budget_bytes": 1 << 30,
                                                 "headroom_bytes": 2 << 30,
                                                 "huge_page_budget_bytes": 1 << 30},
         "frozen §7 knob map drifted")
    # Per-arm THP minimum (design §7): 256 KiB on every u256k-derived arm.
    need(all(expected_thp(a)["min_bytes"] == 256 << 10 for a in THP_ARMS),
         "per-arm THP minimum wrong")
    need(not STACK_ARMS and not CACHE2G_ARMS and not P601_CACHE_ARMS,
         "P607 carries no stack/cache2g arms")
    # Slot yml contract (P454 line-based parse discipline).
    check_slot_yml_contract()
    # Full collect+reduce for every scenario on synthetic fixtures.
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(prefix="p607-selftest-") as td:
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
    # Broken control anchor: every timing verdict becomes UNKNOWN (§8(a):
    # the reducer never invents a verdict; the up-to-two-repeat procedure
    # is a DISPATCH decision, documented in the README, not reducer math).
    with tempfile.TemporaryDirectory(prefix="p607-selftest-ctl-") as td:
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
    # parts / one part failing, through the frozen rule functions.
    for name, ok in rules.reachability_report():
        need(ok, "synthetic memory/threshold control failed: " + name)
    # §8(e) reachability: parity 1.10 and the control window on BOTH sides
    # with synthetic paired vectors (P603 lesson), via the frozen functions.
    st = p601.stats([1000.0 + i for i in range(20)], [1030.0 + i for i in range(20)],
                    "synthetic control 1.03")
    need(not rules.control_ok(st["ci_lo"], st["ci_hi"]),
         "control 1.03 must be OUTSIDE [0.98, 1.02] (rejectable)")
    st = p601.stats([1000.0 + i for i in range(20)], [1005.0 + i for i in range(20)],
                    "synthetic control 1.005")
    need(rules.control_ok(st["ci_lo"], st["ci_hi"]),
         "control 1.005 must be INSIDE [0.98, 1.02] (reachable)")
    st = p601.stats([1050.0 + i for i in range(20)], [1000.0 + i for i in range(20)],
                    "synthetic parity 1.05")
    need(rules.parity_pass(st["ci_hi"]), "parity 1.05 must pass 1.10 (reachable)")
    st = p601.stats([1150.0 + i for i in range(20)], [1000.0 + i for i in range(20)],
                    "synthetic parity 1.15")
    need(not rules.parity_pass(st["ci_hi"]), "parity 1.15 must fail 1.10 (rejectable)")
    # Real-form controls: a u256k-derived synthetic record carries NEITHER
    # p600_stack NOR thp_config; the sefer baseline keeps its P601 shape.
    rec_new = synthetic_record("large_dense", "p607_b1g", 1, True)
    rec_base = synthetic_record("large_dense", "sefer", 1, True)
    need("p600_stack" not in rec_new and "thp_config" not in rec_new,
         "p607 arm real form: no p600_stack/thp_config")
    need("p600_stack" not in rec_base and "thp_config" not in rec_base,
         "sefer baseline real form unchanged")
    need(rec_new.get("p429_activation", {}).get("requested") ==
         {"prefault_fresh_large": False, "prefer_used_large_prefix": False},
         "p607 arm P429 levers OFF")
    # Committed fixtures end to end (fixture, not data).
    import p607_fixture as fx
    fx.run_fixture_selftest()
    # Diff 3b positive: a u256k-derived record WITHOUT thp_config must PASS
    # the full collect+reduce — judge-internal thp_die is the oracle.
    with tempfile.TemporaryDirectory(prefix="p607-selftest-nothp-") as td:
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        for series in ("clean.jsonl", "diag.jsonl"):
            rows = load_jsonl(os.path.join(out, series))
            changed = 0
            for r in rows:
                if r["slot_arm"] == "p607_b512m":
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
             "diff 3b: missing thp_config on a p607 arm must pass the full reduce")
    # Diff 3b negative: a PRESENT thp_config on a p607_* arm (with any
    # content) must fail closed — the frozen emission list cannot emit it.
    with tempfile.TemporaryDirectory(prefix="p607-selftest-thppresent-") as td:
        out = _write_fixtures(os.path.join(td, "large_dense"), "large_dense")
        collect("large_dense", out)
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p607_b1g":
                r["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
        try:
            with redirect_stdout(StringIO()):
                reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                       "large_dense", os.path.join(out, "host.txt"))
        except (Fail, OSError):
            pass
        else:
            raise Fail("diff 3b negative accepted: present thp_config on p607 arm passed")
    # Fail-closed negatives (adapted subset of the P601/P606 negative battery).
    def expect_fail(scenario, mutate, what):
        with tempfile.TemporaryDirectory(prefix="p607-selftest-neg-") as td:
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

    def add_p600_stack(out):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p607_b1g":
                r["p600_stack"] = {"requested": {}, "publication": {}, "resolved": {}}
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
    expect_fail("large_dense", add_p600_stack, "unexpected p600_stack on a p607 arm")

    def add_thp_config(out):
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p607_b1g":
                r["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
        _write_jsonl(os.path.join(out, "clean.jsonl"), rows)
    expect_fail("large_dense", add_thp_config, "unexpected thp_config on a p607 arm")

    def unknown_arm(out):
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p607_b1g":
                r.update(slot_arm="sefer_thp2", arm="sefer_thp2")
        _write_jsonl(os.path.join(out, "diag.jsonl"), rows)
    expect_fail("large_dense", unknown_arm, "P601 arm label rejected in P607 slot")
    print("P607 slot selftest: PASS (10-arm ABBA, strict collect, real P607 arm "
          "form [no p600_stack/thp_config on u256k-derived arms], control anchor "
          "gating, frozen-rule verdicts + §8(e) reachability, slot yml contract, "
          "committed pass/fail/void fixtures, memory both-parts controls, "
          "fail-closed negatives)")


def journal_arms_match():
    return ",".join(ARMS) == ("sefer,sefer_control,p606_u256k,mi,"
                              "p607_b1g,p607_b512m,p607_b256m,"
                              "p607_h512m,p607_thp_cap,p607_b1g_cap")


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
    m = sub.add_parser("manifest")
    m.add_argument("out")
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
        elif a.cmd == "manifest":
            manifest(a.out)
        else:
            p.error("use --selftest, journal, collect, reduce, or manifest")
    except (Fail, OSError, ValueError, KeyError, TypeError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
