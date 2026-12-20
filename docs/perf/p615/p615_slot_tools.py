#!/usr/bin/env python3
"""P615 fault-path slot strict manual-slot tooling (task #525, parent card
162; design docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md).

Origin and reuse discipline: this module imports the FROZEN
`p607_slot_tools` (docs/perf/p607 — which itself imports the P601 machinery
and the frozen P606/P607 rule functions) and the FROZEN
`p610_slot_tools` (docs/perf/p610). Nothing is copied: the ABBA order
(`order_for`), paired statistics (`stats`, P583/P601 form, Student-t
df=19), strict series validation (`check_series`, `validate_clean`), the
journal emission (`journal`), the record injection (`inject_record`) and
the P607-adapted per-arm validators (`validate_diag`, `validate_thp`) are
the p607/p601 implementations re-used through the same in-memory arm-table
override idiom P607 itself used on P601; the P610 RAW-FILE contract
(`parse_raw`: zero or more `RESULT key=value` preamble lines + exactly one
final JSON record, fail-closed) is imported from `p610_slot_tools`.

The P615-specific layer is ONLY what the design preregisters differently:
arm list (SS2: sefer, sefer_control, p606_u256k, p615_a, p615_b, p615_ab,
mi), diag reps raised to 15 (SS2), the per-arm P429 pairs (the p615 arms
actually enable the dense handles), the block-local order.txt journal of
the collection step (the P610 fix), and the FROZEN SS3 decision rules:
substantial <=> the paired 95% interval UPPER of arm/p606_u256k <= 0.90 OR
the memory reverse rule (median peak-RSS ratio <= 0.90 AND median delta
<= -32 MiB); point estimate <= 0.90 with upper > 0.90 is "indicative,
below the preregistered bar" (no flag ordered, reported as-is); parity
with mi (upper <= 1.10) is a separate reported column; guards fail at
upper > 1.10 vs u256k or a memory breach vs mi (ratio > 1.10 AND delta
> 64 MiB, the frozen dual rule) -> "under a flag"; control anchor
sefer_control in [0.98, 1.02] with the P607 SS8(a) re-dispatch procedure;
outcome letters A/B/C/D; fault/p481 counters are MECHANISM evidence,
never time evidence. The in-run contradiction check (letter D) compares
the in-slot p606_u256k/mi parity interval against the P607 published
upper 1.1209: the letter fires when 1.1209 falls OUTSIDE the interval
(beyond estimator noise).

Subcommands: journal / collect / reduce / manifest (the slot yml steps),
--selftest, --emul (docs/perf/p615/p615_slot_shell_emul.py).
Every deviation exits non-zero. Nothing here fabricates a missing value.
The tool never executes the judge.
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
sys.path[:0] = [os.path.join(PERF, "p607"), os.path.join(PERF, "p610"), HERE]
import p607_slot_tools as p607  # noqa: E402 (frozen P607 adaptation of P601)
import p607_digest_rules as p607rules  # noqa: E402 (frozen P606/P607 rules)
import p610_slot_tools as p610  # noqa: E402 (frozen P610 raw contract)
import p601_slot_tools as p601  # noqa: E402 (re-exported through p607)
from p601_slot_tools import need, Fail  # noqa: E402,F402

# ---- preregistered constants (design SS2/SS3; frozen BEFORE any data) ----
ARMS = ("sefer", "sefer_control", "p606_u256k", "p615_a", "p615_b", "p615_ab", "mi")
NEW_ARMS = ("p615_a", "p615_b", "p615_ab")
TREATMENT_ARMS = NEW_ARMS
BASE_ARM = "p606_u256k"          # the comparison base (owner's denominator)
CONTROL_ARM = "sefer_control"
REFERENCE_ARM = "mi"
SCENARIOS = p601.SCENARIOS       # large_dense, large, wild, phase
PRIMARY_SCENARIO = "large_dense"
CLEAN_REPS = 20
DIAG_REPS = 15                   # design SS2: raised from P607's 5
MIB = p607rules.MIB
# SS3 frozen decision thresholds:
WIN_UPPER_MAX = 0.90             # substantial time rule (UPPER bound)
MEM_WIN_RATIO_MAX = 0.90         # memory reverse rule, part 1
MEM_WIN_DELTA_MAX_BYTES = -32 * 1048576  # memory reverse rule, part 2
GUARD_UPPER_MAX = 1.10           # guard time-ratio upper vs u256k
PARITY_UPPER_MAX = p607rules.PARITY_UPPER_MAX          # 1.10 vs mi
MEM_RATIO_MAX = p607rules.MEM_RATIO_MAX                # 1.10 (dual rule)
MEM_DELTA_MAX_BYTES = p607rules.MEM_DELTA_MAX_BYTES    # 64 MiB (dual rule)
CONTROL_WINDOW = p607rules.CONTROL_WINDOW              # (0.98, 1.02)
P607_U256K_PARITY_UPPER = 1.1209 # P607 published u256k/mi parity upper
# P429 dense-handle pair per arm (the p615 arms actually enable them).
P429_EXPECTED = {"sefer": (False, False), "sefer_control": (False, False),
                 "p606_u256k": (False, False), "p615_a": (True, False),
                 "p615_b": (False, True), "p615_ab": (True, True)}
# Arm-class tables: every u256k-derived arm (the in-slot base and the three
# p615 arms) is a THP arm with the 256 KiB minimum and carries NO external
# thp_config readback (the frozen enabled.rs emission list; judge-internal
# thp_die is the oracle) — exactly the P607 CONFIRMED DEVIATION carried over.
THP_ARMS = {"p606_u256k", *NEW_ARMS}
THP_MIN_BYTES = {a: 256 << 10 for a in THP_ARMS}
CACHE_ARMS = {"sefer", "sefer_control"}
STACK_ARMS = set()
CACHE2G_ARMS = set()
P601_CACHE_ARMS = set()

# ---- in-memory arm-table overrides (the P607-on-P601 idiom, one more hop);
# the frozen module FILES are never touched. -------------------------------
p601.ARMS = ARMS
p601.STACK_ARMS = STACK_ARMS
p601.THP_ARMS = THP_ARMS
p601.CACHE_ARMS = CACHE_ARMS
p601.CACHE2G_ARMS = CACHE2G_ARMS
p601.P601_CACHE_ARMS = P601_CACHE_ARMS
p601.P429_EXPECTED = P429_EXPECTED
p601.TREATMENT_ARMS = TREATMENT_ARMS
p601.DIAG_REPS = DIAG_REPS
p607.ARMS = ARMS
p607.THP_ARMS = THP_ARMS
p607.CACHE_ARMS = CACHE_ARMS
p607.P429_EXPECTED = P429_EXPECTED
p607.THP_MIN_BYTES = THP_MIN_BYTES
p607.NEW_ARMS = NEW_ARMS
p607.STACK_ARMS = STACK_ARMS
p607.CACHE2G_ARMS = CACHE2G_ARMS
p607.P601_CACHE_ARMS = P601_CACHE_ARMS
p607.TREATMENT_ARMS = TREATMENT_ARMS
p607.DIAG_REPS = DIAG_REPS
# Re-export the frozen machinery under its P601 names.
order_for = p601.order_for
load_jsonl = p601.load_jsonl
stats = p601.stats
strict_json_loads = p601.strict_json_loads
tcrit_975 = p601.tcrit_975
parse_raw = p610.parse_raw
RAW_PREAMBLE = p610.RAW_PREAMBLE
HEX40 = p610.HEX40
HEX64 = p610.HEX64
WINPATH = p610.WINPATH


# ---------------------------------------------------------------- synthetic
def synthetic_record(scenario, label, seed, diag):
    """p601_slot_tools.synthetic_record (patched tables) wrapped with the
    P615 REAL-FORM fix: a u256k-derived p615 arm carries NO `thp_config`
    (the frozen enabled.rs emission list; judge-internal config
    verification), and it carries the `p615_stack` oracle object (clean:
    R26-4 half only; diag: + the P481 counters). The frozen P429 validator
    needs positive prefix counters on Handle-B arms, which the P601 model
    only fills for CACHE_ARMS — filled here (synthetic, not data)."""
    r = p601.synthetic_record(scenario, label, seed, diag)
    if label in THP_ARMS:
        # The P607 real form: a u256k-derived arm carries NO thp_config (the
        # frozen enabled.rs emission list; judge-internal thp_die oracle).
        r.pop("thp_config", None)
    if label in NEW_ARMS:
        pf, px = P429_EXPECTED[label]
        pair = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
        st = {"arm": label, "requested": dict(pair), "publication": dict(pair),
              "resolved": dict(pair), "config_conflicts_delta": 0}
        if diag:
            st["counters"] = {"prefault_attempts": 7, "prefault_activations": 7,
                              "prefault_refusals": 0, "prefix_cache_hits": 42,
                              "prefix_tie_deviations": 1}
        r["p615_stack"] = st
        if diag and "p429_activation" in r and r["p429_activation"].get("applicable"):
            if px:
                act = r["p429_activation"]
                act["counters"]["prefix_hits"] = 42
                act["independent_p381_large_cache_hits_delta"] = 42
    # Deterministic bytes: the frozen P601 model builds counter dicts from
    # SET literals whose iteration order varies per process (hash seed);
    # canonicalize the whole record so the committed fixtures are stable.
    return json.loads(json.dumps(r, sort_keys=True))


def _write_fixtures(root, scenario, mult_ns=None, mult_rss=None):
    """Fixture writer (the P601/P607 structure): raw .stdout files carrying
    a `RESULT key=value` preamble + exactly one final JSON record, status
    files, the per-rep ABBA journals AND the block-local order.txt journal
    the collection step validates. `mult_ns`/`mult_rss` are per-label
    multipliers for the synthetic timing/RSS series (fixture shaping only)."""
    mult_ns = mult_ns or {}
    mult_rss = mult_rss or {}
    os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "host.txt"), "w", encoding="utf-8", newline="\n").write("synthetic-host\n")
    with open(os.path.join(root, "order.txt"), "w", encoding="utf-8", newline="\n") as ob:
        for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
            with open(os.path.join(root, series + "_order.txt"), "w", encoding="utf-8", newline="\n") as f:
                for rep in range(1, reps + 1):
                    f.write(f"{rep} " + " ".join(order_for(rep)) + "\n")
            for rep in range(1, reps + 1):
                for pos, arm in enumerate(order_for(rep), 1):
                    ob.write(f"{series}\t{rep}\t{pos}\t{arm}\n")
                    rec = synthetic_record(scenario, arm, 100 + rep, series == "diag")
                    need(not ({"rep", "slot_arm", "host", "position"} & set(rec)),
                         "fixture leaked injected keys")
                    if arm in mult_ns:
                        rec["ns_per_op"] = round(rec["ns_per_op"] * mult_ns[arm](rep), 6)
                    if arm in mult_rss:
                        rec["peak_rss"] = int(rec["peak_rss"] * mult_rss[arm])
                    base = os.path.join(root, f"{series}_{scenario}_{arm}_rep{rep}")
                    with open(base + ".stdout", "w", encoding="utf-8", newline="\n") as f:
                        f.write("RESULT fake_judge=true\nRESULT second_line=v\n"
                                + json.dumps(rec, separators=(",", ":")) + "\n")
                    with open(base + ".status", "w", encoding="utf-8", newline="\n") as f:
                        f.write("0\n")
    return root


# ------------------------------------------------------------------ collect
def collect(scenario, out):
    """P601 file layout + the P610 fail-closed raw contract. Per launch:
    the .stdout file holds zero or more `RESULT key=value` preamble lines
    then EXACTLY ONE final JSON line (p610.parse_raw, fail-closed); the
    order.txt block journal must list every launch as
    `series<TAB>rep<TAB>block-local-position<TAB>label`, positions 1..7
    within the rep's ABBA block, decoded block-locally (never a running
    counter). rep/slot_arm/host are injected via the frozen p600 machinery."""
    need(scenario in SCENARIOS, "invalid scenario")
    host = open(os.path.join(out, "host.txt"), encoding="utf-8").read().strip()
    need(bool(host), "empty host identity")
    collected = {"clean": [], "diag": []}
    block_lines = [l for l in open(os.path.join(out, "order.txt"), encoding="utf-8").read().splitlines() if l.strip()]
    want_block = []
    for series, reps in (("clean", CLEAN_REPS), ("diag", DIAG_REPS)):
        journal = os.path.join(out, series + "_order.txt")
        expected = []
        with open(journal, encoding="utf-8") as f:
            lines = f.read().splitlines()
        need(len(lines) == reps, f"{series}: journal repeat count mismatch")
        for rep, line in enumerate(lines, 1):
            fields = line.split()
            need(len(fields) == len(ARMS) + 1 and fields[0] == str(rep),
                 f"{series}: malformed journal line {rep}")
            need(tuple(fields[1:]) == order_for(rep), f"{series}: ABBA order mismatch at rep {rep}")
            expected.extend((rep, arm) for arm in order_for(rep))
        for rep, arm in expected:
            want_block.append((series, rep, order_for(rep).index(arm) + 1, arm))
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
            # THE P610 FIX: fail-closed parse of the RESULT preamble + the
            # exactly-one final JSON record (imported from frozen p610).
            obj = parse_raw(text)
            row = p601.p600.inject_record(json.dumps(obj, separators=(",", ":")), rep, arm, host, path)
            need(row.get("scenario") == scenario, f"{path}: scenario mismatch")
            need(row.get("arm") == ("sefer" if arm == "sefer_control" else arm), f"{path}: arm mismatch")
            collected[series].append(row)
    got_block = []
    for l in block_lines:
        fields = l.split("\t")
        need(len(fields) == 4, f"order.txt: malformed block line {l!r}")
        series, rep, pos, label = fields[0], fields[1], fields[2], fields[3]
        need(series in ("clean", "diag"), f"order.txt: unknown series {series!r}")
        need(rep.isdigit() and pos.isdigit(), f"order.txt: non-numeric rep/position in {l!r}")
        got_block.append((series, int(rep), int(pos), label))
    need(got_block == want_block,
         "order.txt: block journal mismatch (the ABBA block arm order per launch is preregistered)")
    for series in ("clean", "diag"):
        with open(os.path.join(out, series + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in collected[series]:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")


# ------------------------------------------------------- P615 oracle layer
P615_CLEAN_KEYS = {"arm", "requested", "publication", "resolved", "config_conflicts_delta"}
P615_DIAG_KEYS = P615_CLEAN_KEYS | {"counters"}
P615_PAIR_KEYS = {"prefault_fresh_large", "prefer_used_large_prefix"}
P615_COUNTER_KEYS = {"prefault_attempts", "prefault_activations", "prefault_refusals",
                     "prefix_cache_hits", "prefix_tie_deviations"}


def _validate_p615_stack(rec, arm, what, scenario, diag):
    """Per-record R26-4/R30-8 oracle on a p615 arm record (design SS1(b)):
    the exact-key `p615_stack` object, requested == publication == resolved
    == the arm's preregistered pair, conflicts delta == 0, and — diag build
    only — the five P481 counter deltas with the fail-closed activation
    gates in the PRIMARY scenario `large_dense` ONLY (Handle A:
    prefault_attempts > 0; Handle B: prefix_cache_hits > 0). The guards
    `large`/`wild`/`phase` record the counters WITHOUT gating them (the
    P610 precedent). Counters are MECHANISM evidence, never time evidence."""
    st = rec.get("p615_stack")
    need(isinstance(st, dict), f"{what}: missing p615_stack (R26-4: a p615 arm "
                             "without config evidence is not usable)")
    need(st.get("arm") == arm, f"{what}: p615_stack arm mismatch")
    p601.exact(st, P615_DIAG_KEYS if diag else P615_CLEAN_KEYS, f"{what}.p615_stack")
    pf, px = P429_EXPECTED[arm]
    want = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
    for k in ("requested", "publication", "resolved"):
        p601.exact(st[k], P615_PAIR_KEYS, f"{what}.p615_stack.{k}")
    need(st["requested"] == st["publication"] == st["resolved"] == want,
         f"{what}: P615 request/publication/resolution mismatch")
    p601.integer(st["config_conflicts_delta"], f"{what}.p615_stack.config_conflicts_delta")
    need(st["config_conflicts_delta"] == 0, f"{what}: P615 config conflict nonzero")
    if diag:
        c = st["counters"]
        p601.exact(c, P615_COUNTER_KEYS, f"{what}.p615_stack.counters")
        for k, v in c.items():
            p601.integer(v, f"{what}.p615_stack.counters.{k}")
        if scenario == PRIMARY_SCENARIO:
            if pf:
                need(c["prefault_attempts"] > 0,
                     f"{what}: zero prefault_attempts in {scenario} "
                     "(R30-8: Handle A never activated)")
            if px:
                need(c["prefix_cache_hits"] > 0,
                     f"{what}: zero prefix_cache_hits in {scenario} "
                     "(R30-8: Handle B never activated)")


def _validate_diag(rec, arm, what, scenario):
    if arm in NEW_ARMS:
        _validate_p615_stack(rec, arm, what, scenario, True)
    elif "p615_stack" in rec:
        raise Fail(f"{what}: unexpected p615_stack (P615 arms only)")
    _P601_VALIDATE_DIAG(rec, arm, what, scenario)


def _validate_clean(rec, arm, what):
    if arm in NEW_ARMS:
        _validate_p615_stack(rec, arm, what, None, False)
    elif "p615_stack" in rec:
        raise Fail(f"{what}: unexpected p615_stack (P615 arms only)")
    _P601_VALIDATE_CLEAN(rec, arm, what)


# Saved ORIGINALS before the rebinding (the frozen functions, consumed by
# the frozen check_series through the p601 module globals).
_P601_VALIDATE_DIAG = p607.validate_diag
_P601_VALIDATE_CLEAN = p601.validate_clean
p601.validate_diag = _validate_diag
p601.validate_clean = _validate_clean


# ----------------------------------------------------------------- reduce
def _letter(arm, base_hi, base_gm, med_ratio_base, med_delta_base, parity_hi, arm_med, mi_med, trusted):
    """Frozen SS3 outcome letter for ONE treatment arm (computed from the
    SAME job's clean series; the guards' cross-job prices are named in the
    text, never silently dropped). Unknown/unreachable states never invent
    a verdict."""
    if not trusted:
        return ("UNKNOWN (control anchor outside [0.98, 1.02]; SS8(a): re-dispatch "
                "THIS SAME slot definition up to two additional repeats, then "
                "report UNKNOWN and let the memory rule decide)")
    substantial_time = base_hi <= WIN_UPPER_MAX
    indicative = (not substantial_time) and base_gm <= WIN_UPPER_MAX
    substantial_mem = (med_ratio_base <= MEM_WIN_RATIO_MAX
                       and med_delta_base <= MEM_WIN_DELTA_MAX_BYTES)
    substantial = substantial_time or substantial_mem
    parity_ok = p607rules.parity_pass(parity_hi)
    # dual-rule breach vs mi (the frozen P606 rule function, tuple[0]):
    breach = bool(p607rules.memory_breach(arm_med, mi_med)[0])
    if not substantial:
        body = "no substantial effect by the SS3 time/memory rules"
        if indicative:
            body += ("; INDICATIVE: point estimate <= 0.90 but upper > 0.90 - below "
                     "the preregistered bar, NO flag ordered, reported as-is")
        return "C — " + body
    if parity_ok and not breach:
        return ("A — substantial (>= 10% by the SS3 upper-bound/memory-reverse "
                "rules) with mi parity and no in-job price -> order a "
                "flag-implementation task with the SS4 Documentation plan; the "
                "guard jobs (large/wild/phase) must confirm no guard loss")
    return ("B — substantial with a price (mi parity upper > 1.10 or a memory "
            "breach vs mi under the dual rule, or a guard loss) -> flag under a "
            "narrow documented regime; defaults never change")


def reduce(clean_path, diag_path, scenario, host_path):
    """Thin SS3 reducer: frozen P601 estimator and P606 dual-rule functions;
    P615 thresholds; control anchor gating; per-arm outcome letters; the
    p481/fault counters reported as MECHANISM evidence only."""
    import math
    need(scenario in SCENARIOS, "invalid scenario")
    host = open(host_path, encoding="utf-8").read().strip()
    need(bool(host), "empty host identity")
    clean = p601.check_series(load_jsonl(clean_path), scenario, CLEAN_REPS, True, host)
    diag = p601.check_series(load_jsonl(diag_path), scenario, DIAG_REPS, False, host)
    for rep in range(1, DIAG_REPS + 1):
        for arm in ARMS:
            keys = ("seed", "scale", "ops", "checksum")
            need(tuple(clean[rep, arm][k] for k in keys) == tuple(diag[rep, arm][k] for k in keys),
                 f"rep {rep} {arm}: clean/diag workload identity mismatch")
    times = {a: [clean[r, a]["ns_per_op"] for r in range(1, CLEAN_REPS + 1)] for a in ARMS}
    meds = {a: statistics.median([clean[r, a]["peak_rss"] for r in range(1, CLEAN_REPS + 1)])
            for a in ARMS}
    print(f"scenario={scenario} host={host}; clean={CLEAN_REPS}, diag={DIAG_REPS}; "
          "diagnostic wall time NOT USED")
    # MECHANISM evidence (design SS3): exact fault counters and P481 deltas.
    for arm in ARMS:
        recs = [diag[r, arm] for r in range(1, DIAG_REPS + 1)]
        entry = {"faults": [r.get("faults") for r in recs]}
        if arm in NEW_ARMS:
            cs = [r["p615_stack"]["counters"] for r in recs]
            entry["p615_stack"] = {k: [c[k] for c in cs] for k in P615_COUNTER_KEYS}
        elif arm in THP_ARMS:
            entry["p481"] = "no external readback (frozen emission list; judge-internal oracles)"
        print(f"mechanism[{arm}]: " + json.dumps(entry, sort_keys=True))
    act_summary = {}
    for arm in ARMS:
        if arm == "mi":
            act_summary[arm] = "not_applicable"
        else:
            pf, px = P429_EXPECTED[arm]
            act_summary[arm] = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px,
                                "thp_min_256k": arm in THP_ARMS}
    print("activation oracles: " + json.dumps(act_summary, sort_keys=True))
    # Control anchor (P607 SS8(a) verbatim).
    scontrol = p601.stats(times[CONTROL_ARM], times["sefer"], "sefer_control/sefer")
    trusted = p607rules.control_ok(scontrol["ci_lo"], scontrol["ci_hi"])
    print(f"control CI=[{scontrol['ci_lo']:.6f},{scontrol['ci_hi']:.6f}] in "
          f"[{CONTROL_WINDOW[0]},{CONTROL_WINDOW[1]}]: {'PASS' if trusted else 'timing UNKNOWN'}")
    if not trusted:
        print("SS8(a): re-dispatch THIS SAME slot definition up to two additional "
              "repeats (same commit, same arm list) before any verdict is written; "
              "if the control still fails, report UNKNOWN and let the memory rule decide")
    # Letter D check: the in-slot base/mi parity interval vs the P607 anchor.
    rerun_parity = p601.stats(times[BASE_ARM], times[REFERENCE_ARM], f"{BASE_ARM}/{REFERENCE_ARM}")
    rerun_lo, rerun_hi = rerun_parity["ci_lo"], rerun_parity["ci_hi"]
    d_contradiction = not (rerun_lo <= P607_U256K_PARITY_UPPER <= rerun_hi)
    if scenario == PRIMARY_SCENARIO:
        tag = "IN-RUN CONTRADICTION with P607 (host-class change is the prime suspect); " if d_contradiction else ""
        print(f"{BASE_ARM}/{REFERENCE_ARM} parity CI=[{rerun_lo:.6f},{rerun_hi:.6f}] vs P607 upper "
              f"{P607_U256K_PARITY_UPPER}: {tag}letter D {'FIRES' if d_contradiction else 'does not fire'}")
        letters = {}
        for arm in TREATMENT_ARMS:
            base_cmp = p601.stats(times[arm], times[BASE_ARM], f"{arm}/{BASE_ARM}")
            parity = p601.stats(times[arm], times[REFERENCE_ARM], f"{arm}/{REFERENCE_ARM}")
            med_ratio_base = meds[arm] / meds[BASE_ARM]
            med_delta_base = meds[arm] - meds[BASE_ARM]
            med_ratio_mi = meds[arm] / meds[REFERENCE_ARM]
            med_delta_mi = meds[arm] - meds[REFERENCE_ARM]
            sub = "PASS" if base_cmp["ci_hi"] <= WIN_UPPER_MAX else "NO"
            if not trusted:
                sub = "UNKNOWN"
            ind = ("INDICATIVE (point <= 0.90, upper > 0.90): below the preregistered bar"
                   if not base_cmp["ci_hi"] <= WIN_UPPER_MAX and base_cmp["geomean"] <= WIN_UPPER_MAX else "")
            print(f"dense {arm} vs {BASE_ARM} substantial upper<={WIN_UPPER_MAX}: {sub} "
                  f"CI=[{base_cmp['ci_lo']:.6f},{base_cmp['ci_hi']:.6f}] {ind}")
            print(f"dense {arm} vs {BASE_ARM} memory reverse rule (ratio<={MEM_WIN_RATIO_MAX} "
                  f"AND delta<={MEM_WIN_DELTA_MAX_BYTES / MIB:.0f} MiB): "
                  f"{'PASS' if (med_ratio_base <= MEM_WIN_RATIO_MAX and med_delta_base <= MEM_WIN_DELTA_MAX_BYTES) else 'NO'} "
                  f"ratio={med_ratio_base:.6f} delta_bytes={med_delta_base:.0f}")
            pv = "PASS" if trusted and p607rules.parity_pass(parity["ci_hi"]) else (
                "UNKNOWN" if not trusted else "NO")
            print(f"dense {arm} vs {REFERENCE_ARM} parity upper<={PARITY_UPPER_MAX}: {pv} "
                  f"CI=[{parity['ci_lo']:.6f},{parity['ci_hi']:.6f}]")
            breach_mi = p607rules.memory_breach(meds[arm], meds[REFERENCE_ARM])[0]
            print(f"dense {arm} vs {REFERENCE_ARM} memory dual rule (ratio>{MEM_RATIO_MAX} AND "
                  f"delta>{MEM_DELTA_MAX_BYTES / MIB:.0f} MiB): "
                  f"{'BREACH' if breach_mi else 'no breach'} ratio={med_ratio_mi:.6f} "
                  f"delta_bytes={med_delta_mi:.0f}")
            letters[arm] = _letter(arm, base_cmp["ci_hi"], base_cmp["geomean"], med_ratio_base,
                                   med_delta_base, parity["ci_hi"], meds[arm], meds[REFERENCE_ARM],
                                   trusted)
            print(f"decision[{arm}]: {letters[arm]}")
        if d_contradiction:
            print("letter D: the in-run contradiction with P607 is recorded; the P615 "
                  "arm verdicts above are still computed in-run (all comparisons are "
                  "within-job), but the owner re-scopes before any flag decision")
    else:
        for arm in TREATMENT_ARMS:
            guard = p601.stats(times[arm], times[BASE_ARM], f"guard {arm}/{BASE_ARM}")
            gv = ("within guard" if guard["ci_hi"] <= GUARD_UPPER_MAX
                  else "under a flag (guard time price)") if trusted else "UNKNOWN"
            print(f"{scenario} {arm}/{BASE_ARM} upper<={GUARD_UPPER_MAX}: {gv} "
                  f"CI=[{guard['ci_lo']:.6f},{guard['ci_hi']:.6f}]")
            breach_mi = p607rules.memory_breach(meds[arm], meds[REFERENCE_ARM])[0]
            print(f"{scenario} {arm}/{REFERENCE_ARM} memory dual rule (ratio>{MEM_RATIO_MAX} AND "
                  f"delta>{MEM_DELTA_MAX_BYTES / MIB:.0f} MiB): "
                  f"{'under a flag (guard memory breach)' if breach_mi else 'no breach'} "
                  f"ratio={meds[arm] / meds[REFERENCE_ARM]:.6f} "
                  f"delta_bytes={meds[arm] - meds[REFERENCE_ARM]:.0f}")
    for arm in ARMS:
        need(all(math.isfinite(v) for v in (meds[arm], meds[REFERENCE_ARM])),
             "memory median must be finite")
        print(p607rules.memory_verdict_line(arm, meds[arm], meds[REFERENCE_ARM]))
    print("RESULT UNDER FLAG; no default change")


# ------------------------------------------------- slot yml contract check
def check_slot_yml_contract(slot_path=None):
    """Fail-closed line-based contract check of `p615_slot.yml` (the P454/
    P607 parse discipline): docs-tree-only manual slot; ONE journal --arms
    line listing EXACTLY the frozen SS2 arm order; journal/collect/reduce
    steps invoke p615_slot_tools.py; launches carry the WJ_P615_LABEL
    marker; the diag build carries bench-internals + alloc-decommit; no
    frozen package scripts are invoked."""
    path = pathlib.Path(slot_path or os.path.join(HERE, "p615_slot.yml"))
    text = path.read_text(encoding="utf-8")
    if "\r" in text:
        raise Fail("slot yml contract: CR bytes in p615_slot.yml")
    lines = text.splitlines()
    need("name: p615" in text, "slot yml: workflow name must start with p615")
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
    want = ",".join(ARMS)
    after = arms_lines[0].split("--arms", 1)[1].strip()
    got = after[1:] if after.startswith('"') else after
    got = got.split('"', 1)[0] if after.startswith('"') else got.split()[0]
    need(got == want, f"slot yml: --arms line {got!r} != frozen {want!r}")
    for step in ("journal", "collect", "reduce"):
        need(any(f"p615_slot_tools.py {step}" in l for l in lines),
             f"slot yml: missing p615_slot_tools.py {step} invocation")
    need("p615_slot_tools.py --selftest" in text,
         "slot yml: missing p615_slot_tools.py --selftest step")
    need("--diag-reps 15" in text and "--clean-reps 20" in text,
         "slot yml: rounds must be clean=20, diag=15 (design SS2)")
    code_lines = chr(10).join(l for l in lines if not l.lstrip().startswith("#"))
    need("docs/perf/p606/" not in code_lines and "docs/perf/p607/" not in code_lines
         and "docs/perf/p608/" not in code_lines and "docs/perf/p610/" not in code_lines
         and "docs/perf/p454/" not in code_lines,
         "slot yml: must not invoke frozen slot package scripts")
    need(sum(1 for l in lines if "WJ_P615_LABEL" in l) >= 2,
         "slot yml: launches must carry the WJ_P615_LABEL marker (clean + diag)")
    need(any("name: p615-slot-" in l for l in lines),
         "slot yml: artifact name must start with p615-slot-")
    for feature in ("production", "internals", "large-dense-levers"):
        need(feature in text, f"slot yml: clean/diag build must enable {feature}")
    need("bench-internals" in text and "alloc-decommit" in text,
         "slot yml: diag build must enable bench-internals + alloc-decommit")
    print("p615_slot.yml contract: PASS (7-arm frozen --arms line, clean=20/diag=15, "
          "docs-tree-only manual slot, p615_slot_tools.py invocations, WJ_P615_LABEL)")


# ---------------------------------------------------------------- manifest
def manifest(out_dir):
    """Write manifest.json for a collected run directory: per-file bytes +
    sha256 (the P607 manifest discipline)."""
    root = pathlib.Path(out_dir)
    entries = []
    for p in sorted(root.iterdir()):
        if p.is_file():
            blob = p.read_bytes()
            entries.append({"file": p.name, "bytes": len(blob),
                            "sha256": hashlib.sha256(blob).hexdigest()})
    doc = {"slot": "p615", "arms": list(ARMS), "files": entries}
    (root / "manifest.json").write_text(
        json.dumps(doc, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"manifest: wrote {len(entries)} entries to {root / 'manifest.json'}")


# ------------------------------------------------- committed fixture model
FIXTURE_CASES = {
    # name: (scenario, ns multipliers by label, rss multipliers by label)
    # The DEFAULT shape centers the in-slot p606_u256k/mi parity at the P607
    # published upper 1.1209 so letter D does NOT fire on the base fixture.
    # Base shape: the three p615 arms sit EQUAL to the in-slot base (which is
    # 1.1209x the others, the P607 anchor) -> no substantial effect (C), no D.
    "pass":        ("large_dense", {"p606_u256k": lambda rep: 1.1209,
                                    "p615_a": lambda rep: 1.1209,
                                    "p615_b": lambda rep: 1.1209,
                                    "p615_ab": lambda rep: 1.1209}, {}),
    "win_a":       ("large_dense", {"p606_u256k": lambda rep: 1.1209,
                                    "p615_a": lambda rep: 0.85,
                                    "p615_b": lambda rep: 1.1209,
                                    "p615_ab": lambda rep: 1.1209}, {}),
    "memwin":      ("large_dense", {"p606_u256k": lambda rep: 1.1209,
                                    "p615_a": lambda rep: 0.85,
                                    "p615_b": lambda rep: 1.1209,
                                    "p615_ab": lambda rep: 1.1209},
                    {"p615_a": 0.80}),
    "breach":      ("large_dense", {"p606_u256k": lambda rep: 1.1209,
                                    "p615_a": lambda rep: 0.85,
                                    "p615_b": lambda rep: 1.1209,
                                    "p615_ab": lambda rep: 1.1209},
                    {"p615_a": 1.4}),
    "indicative":  ("large_dense", {"p606_u256k": lambda rep: 1.1209,
                                    # gm exactly 0.90 vs the base, upper ~0.96:
                                    "p615_a": lambda rep: (0.799 if rep % 2 else 1.0125) * 1.1209,
                                    "p615_b": lambda rep: 1.1209,
                                    "p615_ab": lambda rep: 1.1209}, {}),
    "d_anchor":    ("large_dense", {"p606_u256k": lambda rep: 1.30,
                                    "p615_a": lambda rep: 1.30,
                                    "p615_b": lambda rep: 1.30,
                                    "p615_ab": lambda rep: 1.30}, {}),
    "guard_large": ("large", {"p606_u256k": lambda rep: 1.1209,
                              "p615_a": lambda rep: 1.1209,
                              "p615_b": lambda rep: 1.1209,
                              "p615_ab": lambda rep: 1.1209}, {}),
}


def generate_case(case, target):
    """Regenerate ONE committed fixture case end to end (fixtures ->
    collect -> the normalized clean.jsonl/diag.jsonl pair). Deterministic
    bytes; the selftest compares them against the committed copies and
    never rewrites them (the frozen p607_fixture self-rewrite defect is
    not repeated)."""
    scenario, mult_ns, mult_rss = FIXTURE_CASES[case]
    with tempfile.TemporaryDirectory(prefix="p615-fixture-") as td:
        out = _write_fixtures(os.path.join(td, case), scenario,
                              dict(mult_ns), dict(mult_rss))
        collect(scenario, out)
        dst = pathlib.Path(target) / case
        dst.mkdir(parents=True, exist_ok=True)
        for name in ("clean.jsonl", "diag.jsonl"):
            blob = (pathlib.Path(out) / name).read_bytes()
            (dst / name).write_bytes(blob)


FIXTURES = pathlib.Path(HERE) / "fixtures"


def fixture_rows(case):
    clean = load_jsonl(str(FIXTURES / case / "clean.jsonl"))
    diag = load_jsonl(str(FIXTURES / case / "diag.jsonl"))
    return clean, diag


def run_reduce_case(case, quiet=True):
    """check_series + reduce on a committed fixture; returns the transcript."""
    from contextlib import redirect_stdout
    from io import StringIO
    scenario = FIXTURE_CASES[case][0]
    clean, diag = fixture_rows(case)
    c = p601.check_series(clean, scenario, CLEAN_REPS, True, "synthetic-host")
    d = p601.check_series(diag, scenario, DIAG_REPS, False, "synthetic-host")
    with tempfile.TemporaryDirectory(prefix="p615-case-") as td:
        cp, dp = os.path.join(td, "c.jsonl"), os.path.join(td, "d.jsonl")
        hp = os.path.join(td, "host.txt")
        for path, rows in ((cp, clean), (dp, diag)):
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                for row in rows:
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
        with open(hp, "w", encoding="utf-8", newline="\n") as f:
            f.write("synthetic-host\n")
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(cp, dp, scenario, hp)
        return buf.getvalue()


# ---------------------------------------------------------------- selftest
def selftest():
    need(len(ARMS) == 7 and len(set(ARMS)) == 7, "arm count")
    need(order_for(1) == ARMS and order_for(2) == tuple(reversed(ARMS)), "ABBA order")
    label_total = {a: 0 for a in ARMS}
    seen_positions = {a: set() for a in ARMS}
    for r in range(1, CLEAN_REPS + 1):
        shift = ((r - 1) // 2) % len(ARMS)
        shifted = ARMS[shift:] + ARMS[:shift]
        want = tuple(reversed(shifted)) if r % 2 == 0 else shifted
        need(order_for(r) == want, f"ABBA cyclic order at rep {r}")
        for pos, label in enumerate(order_for(r)):
            label_total[label] += 1
            seen_positions[label].add(pos)
    need(all(v == CLEAN_REPS for v in label_total.values()), "ABBA per-label total")
    need(all(len(p) == len(ARMS) for p in seen_positions.values()),
         "every label occupies every block position across the clean series")
    for r in range(1, CLEAN_REPS, 2):
        odd, even = order_for(r), order_for(r + 1)
        for label in ARMS:
            need(odd.index(label) + even.index(label) == len(ARMS) - 1,
                 f"ABBA pair at rep {r}: {label} positions not complementary")
    need(set(P429_EXPECTED) == set(ARMS) - {"mi"}, "arm tables")
    need(P429_EXPECTED["p615_a"] == (True, False)
         and P429_EXPECTED["p615_b"] == (False, True)
         and P429_EXPECTED["p615_ab"] == (True, True)
         and P429_EXPECTED["p606_u256k"] == (False, False),
         "frozen P429 pairs drifted")
    # Frozen SS3 thresholds appear verbatim in the constants; the estimator
    # and the dual-rule functions are the frozen p601/p606 implementations.
    need(WIN_UPPER_MAX == 0.90 and MEM_WIN_RATIO_MAX == 0.90
         and MEM_WIN_DELTA_MAX_BYTES == -32 * 1048576
         and GUARD_UPPER_MAX == 1.10 and DIAG_REPS == 15 and CLEAN_REPS == 20,
         "frozen SS3 constants drifted")
    need(p607rules.PARITY_UPPER_MAX == 1.10
         and p607rules.MEM_RATIO_MAX == 1.10
         and p607rules.MEM_DELTA_MAX_BYTES == 64 * 1048576
         and p607rules.CONTROL_WINDOW == (0.98, 1.02),
         "frozen P606/P607 rule constants drifted")
    need(P607_U256K_PARITY_UPPER == 1.1209, "P607 parity anchor drifted")
    # SS3 reachability on synthetic paired vectors (P603 lesson) through the
    # frozen estimator: 0.90 upper boundary on both sides, control window on
    # both sides, parity boundary.
    st = p601.stats([900.0] * 20, [1000.0] * 20, "synthetic win 0.90")
    need(st["geomean"] <= WIN_UPPER_MAX and st["ci_hi"] <= WIN_UPPER_MAX,
         "constant 0.90 ratio must reach the substantial rule (upper <= 0.90)")
    st = p601.stats([901.0] * 20, [1000.0] * 20, "synthetic just-above 0.90")
    need(st["geomean"] > WIN_UPPER_MAX or st["ci_hi"] > WIN_UPPER_MAX,
         "just above 0.90 must not pass the substantial rule")
    st = p601.stats([1000.0 + i for i in range(20)], [980.0 + i for i in range(20)],
                    "synthetic control 1.02-ish")
    need(not p607rules.control_ok(st["ci_lo"], st["ci_hi"]),
         "control ~1.0204 must be OUTSIDE [0.98, 1.02] (rejectable)")
    st = p601.stats([1000.0 + i for i in range(20)], [1005.0 + i for i in range(20)],
                    "synthetic control 1.005")
    need(p607rules.control_ok(st["ci_lo"], st["ci_hi"]),
         "control 1.005 must be INSIDE [0.98, 1.02] (reachable)")
    st = p601.stats([1050.0 + i for i in range(20)], [1000.0 + i for i in range(20)],
                    "synthetic parity 1.05")
    need(p607rules.parity_pass(st["ci_hi"]), "parity 1.05 must pass 1.10 (reachable)")
    st = p601.stats([1150.0 + i for i in range(20)], [1000.0 + i for i in range(20)],
                    "synthetic parity 1.15")
    need(not p607rules.parity_pass(st["ci_hi"]), "parity 1.15 must fail 1.10 (rejectable)")
    # Memory reverse-rule boundaries (exact): ratio 0.90 AND delta -32 MiB is
    # the inclusive pass edge; delta -20 MiB at ratio 0.90 must NOT pass.
    need(180 * MIB / (200 * MIB) <= MEM_WIN_RATIO_MAX
         and not (180 * MIB / (200 * MIB) <= MEM_WIN_RATIO_MAX
                  and (180 * MIB - 200 * MIB) <= MEM_WIN_DELTA_MAX_BYTES),
         "ratio 0.90 with delta -20 MiB must NOT pass the reverse rule")
    need(168 * MIB / (200 * MIB) <= MEM_WIN_RATIO_MAX
         and (168 * MIB - 200 * MIB) <= MEM_WIN_DELTA_MAX_BYTES,
         "ratio 0.84 with delta -32 MiB must pass the reverse rule (inclusive edge)")
    # Dual-rule boundaries (frozen P606 functions, both parts reachable).
    need(not p607rules.memory_breach(704 * MIB, 640 * MIB)[0],
         "ratio exactly 1.10 AND delta exactly 64 MiB must not breach (dual rule, inclusive)")
    need(p607rules.memory_breach(704 * MIB + 1, 640 * MIB)[0],
         "just above the 1.10/64 MiB edge must breach (dual rule)")
    need(not p607rules.memory_breach(1065 * MIB, 1000 * MIB)[0],
         "delta > 64 MiB with ratio <= 1.10 must NOT breach (dual rule, both parts)")
    # P610 raw contract reachability (imported parse_raw, subset).
    ok = 'RESULT k=v\n{"a": 1}\n'
    need(parse_raw(ok) == {"a": 1}, "parse_raw must accept preamble + one JSON line")
    need(parse_raw('{"a": 1}\n') == {"a": 1}, "parse_raw must accept zero preamble lines")
    for bad in ('', '{"a": 1}', '{"a": 1}\n\n', '{"a": 1}\n{"b": 2}\n',
                'RESULT k=v\n{"a": 1}\nRESULT k2=v2\n', 'RESULT k=v extra\n{"a": 1}\n',
                '\r\n{"a": 1}\n'):
        try:
            parse_raw(bad)
            raise AssertionError("parse_raw accepted bad raw: %r" % bad)
        except p610.Invalid:
            pass
    # Slot yml contract (P454 line-based parse discipline).
    check_slot_yml_contract()
    # Committed fixtures end to end: letters, control gating, D anchor.
    transcripts = {}
    for case in FIXTURE_CASES:
        t = run_reduce_case(case)
        transcripts[case] = t
        need("RESULT UNDER FLAG" in t and "control CI=" in t, f"{case}: reduce transcript")
    need("decision[p615_a]: C" in transcripts["pass"]
         and "decision[p615_b]: C" in transcripts["pass"]
         and "letter D does not fire" in transcripts["pass"],
         "pass fixture must yield C letters and no D")
    need("decision[p615_a]: A" in transcripts["win_a"], "win_a fixture must yield A")
    need("decision[p615_a]: A" in transcripts["memwin"]
         and "memory reverse rule" in transcripts["memwin"],
         "memwin fixture must yield A via the memory reverse rule")
    need("decision[p615_a]: B" in transcripts["breach"], "breach fixture must yield B")
    need("INDICATIVE" in transcripts["indicative"]
         and "decision[p615_a]: C" in transcripts["indicative"],
         "indicative fixture must be reported below the bar (no flag)")
    need("letter D FIRES" in transcripts["d_anchor"]
         and "decision[p615_a]: C" in transcripts["d_anchor"],
         "d_anchor fixture must record the P607 contradiction with in-run verdicts")
    need(transcripts["guard_large"].count("within guard") == len(TREATMENT_ARMS),
         "guard fixture must print within-guard lines for all three arms")
    need("UNKNOWN" not in transcripts["pass"], "pass fixture control must PASS")
    # Drift guard: regenerate every committed fixture and compare bytes.
    with tempfile.TemporaryDirectory(prefix="p615-drift-") as td:
        for case in FIXTURE_CASES:
            generate_case(case, td)
            for name in ("clean.jsonl", "diag.jsonl"):
                want = (FIXTURES / case / name).read_bytes()
                got = (pathlib.Path(td) / case / name).read_bytes()
                need(want == got, f"committed fixture drift: {case}/{name}")
    # Collect-level positives and negatives on a freshly generated run dir.
    scenario = FIXTURE_CASES["pass"][0]
    def expect_collect_fail(mutate, what):
        with tempfile.TemporaryDirectory(prefix="p615-neg-") as td:
            out = _write_fixtures(os.path.join(td, "run"), scenario,
                                  dict(FIXTURE_CASES["pass"][1]),
                                  dict(FIXTURE_CASES["pass"][2]))
            mutate(out)
            try:
                collect(scenario, out)
            except (Fail, OSError, ValueError):
                return
            raise Fail("collect accepted: " + what)
    def two_json(out):
        p = os.path.join(out, f"diag_{scenario}_p615_a_rep1.stdout")
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write('{"second": true}\n')
    expect_collect_fail(two_json, "a raw file with two JSON lines")
    def bad_preamble(out):
        p = os.path.join(out, f"clean_{scenario}_sefer_rep1.stdout")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write('result k=v\n{"scenario": "%s", "arm": "sefer"}\n' % scenario)
    expect_collect_fail(bad_preamble, "a lowercase RESULT preamble line")
    def bad_block(out):
        p = os.path.join(out, "order.txt")
        lines = open(p, encoding="utf-8").read().splitlines()
        lines[3] = "clean\t1\t7\tmi"
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(l + "\n" for l in lines))
    expect_collect_fail(bad_block, "a corrupted order.txt block journal")
    def bad_status(out):
        p = os.path.join(out, f"diag_{scenario}_mi_rep1.status")
        open(p, "w", encoding="utf-8", newline="\n").write("2\n")
    expect_collect_fail(bad_status, "a nonzero launch status")
    # Record-level negatives (diag oracles of the frozen + P615 layers).
    def expect_reduce_fail(case, mutate, what):
        with tempfile.TemporaryDirectory(prefix="p615-red-neg-") as td:
            scenario2 = FIXTURE_CASES[case][0]
            out = _write_fixtures(os.path.join(td, "run"), scenario2,
                                  dict(FIXTURE_CASES[case][1]),
                                  dict(FIXTURE_CASES[case][2]))
            collect(scenario2, out)
            rows = load_jsonl(os.path.join(out, "diag.jsonl"))
            for r in rows:
                mutate(r)
            with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
                for row in rows:
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
            try:
                from contextlib import redirect_stdout
                from io import StringIO
                with redirect_stdout(StringIO()):
                    reduce(os.path.join(out, "clean.jsonl"),
                           os.path.join(out, "diag.jsonl"), scenario2,
                           os.path.join(out, "host.txt"))
            except (Fail, OSError, ValueError):
                return
            raise Fail("reduce accepted: " + what)
    def pop_stack(r):
        if r["slot_arm"] == "p615_a":
            del r["p615_stack"]
    expect_reduce_fail("pass", pop_stack, "diag p615_a without p615_stack")
    def add_stack(r):
        if r["slot_arm"] == "sefer":
            r["p615_stack"] = {"arm": "sefer"}
    expect_reduce_fail("pass", add_stack, "p615_stack on a sefer record")
    def conflict(r):
        if r["slot_arm"] == "p615_a":
            r["p615_stack"]["config_conflicts_delta"] = 1
    expect_reduce_fail("pass", conflict, "nonzero P615 conflict delta")
    def flip_pair(r):
        if r["slot_arm"] == "p615_b":
            r["p615_stack"]["requested"] = {"prefault_fresh_large": True,
                                            "prefer_used_large_prefix": False}
    expect_reduce_fail("pass", flip_pair, "P615 requested pair mismatch")
    def no_activation_a(r):
        if r["slot_arm"] == "p615_a":
            r["p615_stack"]["counters"]["prefault_attempts"] = 0
    expect_reduce_fail("pass", no_activation_a,
                       "zero prefault_attempts on Handle A in large_dense (R30-8)")
    def no_activation_b(r):
        if r["slot_arm"] == "p615_b":
            r["p615_stack"]["counters"]["prefix_cache_hits"] = 0
    expect_reduce_fail("pass", no_activation_b,
                       "zero prefix_cache_hits on Handle B in large_dense (R30-8)")
    def bad_counter_shape(r):
        if r["slot_arm"] == "p615_ab":
            r["p615_stack"]["counters"]["extra"] = 1
    expect_reduce_fail("pass", bad_counter_shape, "extra P481 counter key")
    # phase: the activation gates are deliberately NOT applied there.
    with tempfile.TemporaryDirectory(prefix="p615-phase-ok-") as td:
        out = _write_fixtures(os.path.join(td, "run"), "phase",
                              dict(FIXTURE_CASES["pass"][1]),
                              dict(FIXTURE_CASES["pass"][2]))
        collect("phase", out)
        rows = load_jsonl(os.path.join(out, "diag.jsonl"))
        for r in rows:
            if r["slot_arm"] in NEW_ARMS:
                for k in ("prefault_attempts", "prefault_activations"):
                    r["p615_stack"]["counters"][k] = 0
                r["p615_stack"]["counters"]["prefix_cache_hits"] = 0
        with open(os.path.join(out, "diag.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                   "phase", os.path.join(out, "host.txt"))
    # clean records must NOT carry the diag counters.
    def clean_counters(out):
        pass
    with tempfile.TemporaryDirectory(prefix="p615-clean-neg-") as td:
        out = _write_fixtures(os.path.join(td, "run"), scenario,
                              dict(FIXTURE_CASES["pass"][1]),
                              dict(FIXTURE_CASES["pass"][2]))
        collect(scenario, out)
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "p615_a":
                r["p615_stack"]["counters"] = {}
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        try:
            from contextlib import redirect_stdout
            from io import StringIO
            with redirect_stdout(StringIO()):
                reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                       scenario, os.path.join(out, "host.txt"))
        except (Fail, OSError):
            pass
        else:
            raise Fail("clean record with counters accepted")
    # Broken control anchor: every timing verdict becomes UNKNOWN (SS8(a)).
    with tempfile.TemporaryDirectory(prefix="p615-ctl-") as td:
        out = _write_fixtures(os.path.join(td, "run"), scenario,
                              dict(FIXTURE_CASES["pass"][1]),
                              dict(FIXTURE_CASES["pass"][2]))
        collect(scenario, out)
        rows = load_jsonl(os.path.join(out, "clean.jsonl"))
        for r in rows:
            if r["slot_arm"] == "sefer_control":
                r["ns_per_op"] = r["ns_per_op"] * 1.10
        with open(os.path.join(out, "clean.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        from contextlib import redirect_stdout
        from io import StringIO
        buf = StringIO()
        with redirect_stdout(buf):
            reduce(os.path.join(out, "clean.jsonl"), os.path.join(out, "diag.jsonl"),
                   scenario, os.path.join(out, "host.txt"))
        broken = buf.getvalue()
        need("timing UNKNOWN" in broken and "SS8(a)" in broken,
             "broken control anchor must yield timing UNKNOWN with the SS8(a) procedure")
        need(all("UNKNOWN" in l for l in broken.splitlines() if "decision[" in l),
             "broken control: every outcome letter must be UNKNOWN")
    # The emulator file exists and LOADS by path (under -I the script dir is
    # off sys.path; the --emul mode resolves it the same way).
    import importlib.util
    emu_path = pathlib.Path(__file__).resolve().with_name("p615_slot_shell_emul.py")
    need(emu_path.is_file(), "missing emulator file: p615_slot_shell_emul.py")
    print("P615 slot tools selftest: PASS (7-arm ABBA clean=20/diag=15, SS3 frozen "
          "thresholds reachable both sides, slot yml contract, committed A/B/C/D/"
          "indicative/pass/guard fixtures with drift guard, P610 raw contract, "
          "R26-4/R30-8 record oracles, phase non-gating, SS8(a) control gating)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--emul", action="store_true")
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
    f = sub.add_parser("fixtures")
    f.add_argument("--target", required=True)
    a = p.parse_args()
    try:
        if a.selftest:
            selftest()
        elif a.emul:
            # Load the emulator BY PATH next to this script: under `python
            # -I` the script directory is NOT on sys.path, so a plain
            # import fails. Bind this running module first so no second
            # (re-)import of the patch chain happens.
            import importlib.util
            sys.modules.setdefault("p615_slot_tools", sys.modules[__name__])
            emu_path = pathlib.Path(__file__).resolve().with_name(
                "p615_slot_shell_emul.py")
            spec = importlib.util.spec_from_file_location(
                "p615_slot_shell_emul", emu_path)
            emu = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(emu)
            return emu.emul()
        elif a.cmd == "reduce":
            reduce(a.clean, a.diag, a.scenario, a.host_file)
        elif a.cmd == "collect":
            collect(a.scenario, a.out)
        elif a.cmd == "journal":
            p601.journal(a.out, a.arms, a.clean_reps, a.diag_reps)
        elif a.cmd == "manifest":
            manifest(a.out)
        elif a.cmd == "fixtures":
            for case in FIXTURE_CASES:
                generate_case(case, a.target)
                print(f"fixtures: regenerated {case}")
        else:
            p.error("use --selftest, --emul, journal, collect, reduce, manifest, or fixtures")
    except (Fail, OSError, ValueError, KeyError, TypeError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
