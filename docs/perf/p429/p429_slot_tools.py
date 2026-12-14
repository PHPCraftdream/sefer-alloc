#!/usr/bin/env python3
"""P429 large-dense lever slot tooling: strict loader, oracles, reducer.

Imports the strict JSON loader/reducer support from the landed P426/P427
slot tools (NO code copies):

  - docs/perf/p426/p426_slot_tools.py : strict_json_loads (duplicate-key
    rejection), Fail
  - docs/perf/p427/p427_slot_tools.py : paired_stats / tcrit_975
    (two-sided Student t on log ratios, df = REPS - 1 = 19)

Record shape evidence (repository-relative):
  - docs/perf/p410/results/guard-large_dense-48497073815/raw.jsonl :
    CLEAN large_dense record shape. Root keys include scenario, arm, seed,
    scale, ops, ns_per_op, peak_rss (BYTES), end_rss, checksum, user_ms,
    kernel_ms, faults. NO phase_deltas, NO phase_diag, NO tail_phase_minflt,
    NO flush_ablation in the clean series.
  - docs/perf/p427/results/growmix/judge_growmix_sefer_on_rep1.json :
    the ONLY landed diagnostic `phase_deltas` shape (P421 source):
    {"scenario": "growmix", "phases": [{"label", "start", "end",
    "deltas": {minflt, majflt, utime_us, stime_us}, "reason"}, ...]}.
    Its labels are `fill_complete` / `free_complete` / `window_end` and its
    producer `examples/g1_wild_judge/phase_diag.rs` supports ONLY the
    scenarios grow64 / growmix / regrow / wild / phase — it has NO
    alloc/write/free phase points and does NOT run for `large_dense` or
    `large`. THEREFORE the P429 diagnostic timing/rusage windows are NOT
    currently supplied: this tooling treats them as UNAVAILABLE (reported,
    never parsed or invented) pending the p468-owned judge integration.
    `tail_phase_minflt` exists only in the tail-diag build and is NOT
    assumed here; the root `phase_diag` key does not exist in any landed
    record. Because BOTH the diagnostic windows and the activation
    objects are absent, this one-shot slot CANNOT yield valid decision
    data until the judge diagnostics are supplied (nothing in
    arm.rs/dispatch.rs can append output keys or add phase hooks).

Env-distinction rule: the label env var WJ_P429_LABEL is REQUIRED and
must be NONEMPTY. Absent and present-but-empty are distinct conditions;
present-empty is a hard failure (never treated as absent).

peak_rss is in BYTES in every landed record (P427 commit
"bench(perf): P427 reducer reads the judge's peak_rss as bytes, not KiB");
the memory rule divides by 1,048,576 exactly once.

No measured-data results and no default recommendation are produced by
this file; it is measurement-only tooling for owner #427.
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p426"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p427"))

from p426_slot_tools import Fail, strict_json_loads  # noqa: E402
from p427_slot_tools import paired_stats, tcrit_975  # noqa: E402

# --- Slot constants --------------------------------------------------------

SCENARIOS = ("large_dense", "large")   # dense treatment; large = sparse control
CLEAN_LABELS = ("sefer", "sefer_off_control", "sefer_prefault",
                "sefer_prefer_prefix", "mi", "sys")
# Base arm the judge CLI invokes for each label (the judge arm parser is
# NOT extended by a base-arm change; the two lever arms are NEW judge arms).
BASE_ARM = {"sefer": "sefer", "sefer_off_control": "sefer",
            "sefer_prefault": "sefer_prefault",
            "sefer_prefer_prefix": "sefer_prefer_prefix",
            "mi": "mi", "sys": "sys"}
# `sefer` appears TWICE in the rotation: the FIRST sample is the reference
# `sefer` label, the SECOND is the OFF control (`sefer_off_control`) - an
# identical baseline arm used only as a repeatability/OFF-validity control.
OFF_CONTROL_LABEL = "sefer_off_control"
LEVER_PAIRS = {"sefer_prefault": "sefer", "sefer_prefer_prefix": "sefer"}
PARITY_ARM = "mi"
CLEAN_REPS = 20
DIAG_REPS = 5
DF = CLEAN_REPS - 1                    # 19, per preregistration

# Preregistered thresholds (P429 design doc, verbatim before any data):
WIN_CEIL = 0.95        # upper 95% CI <= 0.95 AND significant => >=5% win
REJECT_FLOOR = 0.95    # lower CI > 0.95 => reject the >=5% win
OFF_CTRL_BAND = (0.98, 1.02)   # OFF-control/OFF CI must be entirely inside
PARITY_CEIL = 1.10     # parity only if upper CI ON/mi <= 1.10
SPARSE_HARM_CEIL = 1.00  # sparse ON/OFF upper CI must be <= 1.00
RSS_RATIO_RULE = 1.10
RSS_DELTA_MIB = 64.0

# Diagnostic timing/rusage windows: NOT SUPPLIED by the landed judge.
# `phase_diag.rs` labels grow64/growmix-style boundaries and supports only
# grow64/growmix/regrow/wild/phase — it has NO alloc_window/write_window/
# free_window phase points and does not run for large_dense/large. The
# slot therefore treats the diagnostic window series as UNAVAILABLE
# (fail-closed, reported) pending the p468-owned judge integration; it
# NEVER parses phase boundaries or invents window labels.
DIAG_WINDOWS_STATUS = "unavailable"
RUSAGE_KEYS = ("minflt", "majflt", "utime_us", "stime_us")

# Diagnostic root keys attached by the slot. The REAL G1 judge stdout
# record (enabled.rs JSON, :980) carries NEITHER root `rep` NOR root
# `slot_arm` - the slot injects BOTH as NEW root keys. A collision with
# an existing judge key is a hard failure.
INJECTED_KEYS = ("rep", "slot_arm")

LABEL_ENV = "WJ_P429_LABEL"


# --- Slot-label record loading ---------------------------------------------


def parse_judge_stdout(text: str, what: str) -> dict:
    """Parse judge stdout where RESULT lines PRECEDE the single JSON line.

    Only the ONE JSON object line is parsed (strictly, duplicate keys are an
    error); the RESULT lines are preserved verbatim on the record under the
    NEW key `result_lines` and are never interpreted as data.
    """
    lines = text.split("\n")
    json_idx = [i for i, l in enumerate(lines) if l.strip().startswith("{")]
    if len(json_idx) != 1:
        raise Fail(f"{what}: expected exactly one JSON line, "
                   f"found {len(json_idx)}")
    rec = strict_json_loads(lines[json_idx[0]], what)
    if not isinstance(rec, dict):
        raise Fail(f"{what}: record is not a JSON object")
    rec["result_lines"] = [l for l in lines[:json_idx[0]] if l.strip()]
    return rec


def inject_slot_keys(rec: dict, slot_arm: str, rep: int, what: str) -> None:
    """Attach the slot labels.

    The REAL G1 judge stdout record (enabled.rs JSON) carries NEITHER a
    root `rep` NOR a root `slot_arm` (the `rep` in the P410 raw.jsonl
    was injected by the P410 slot itself): the slot therefore injects
    BOTH as NEW root keys. A collision with EITHER existing judge key
    is a hard failure; `rep` is never validated as preexisting.
    """
    for key, val in (("rep", rep), ("slot_arm", slot_arm)):
        if key in rec:
            raise Fail(f"{what}: {key} {rec[key]!r} already present (an "
                       "injected key colliding with an EXISTING judge key "
                       "is a hard failure; rep and slot_arm must be NEW "
                       "root keys)")
        rec[key] = val


def check_injected_keys(rec: dict, slot_arm: str, rep: int, what: str) -> None:
    """Verify the slot labels on an ALREADY-COLLECTED record.

    Collected records had rep/slot_arm injected at collect() time; the
    reduce/oracle paths must not re-inject (that would collide with the
    injected keys) - they only verify the labels match the file identity.
    """
    if rec.get("rep") != rep or rec.get("slot_arm") != slot_arm:
        raise Fail(f"{what}: injected labels rep={rec.get('rep')!r} "
                   f"slot_arm={rec.get('slot_arm')!r} do not match the "
                   f"file identity rep={rep!r} slot_arm={slot_arm!r}")


def check_env_label(env_value: str | None, what: str) -> None:
    """Absent != present-empty: present-empty is a hard failure."""
    if env_value is None:
        raise Fail(f"{what}: {LABEL_ENV} is ABSENT (the slot must export it "
                   "for every judge invocation)")
    if env_value == "":
        raise Fail(f"{what}: {LABEL_ENV} is present but EMPTY (present-empty "
                   f"is distinct from absent and is rejected)")


def load_clean_record(path: str, scenario: str, label: str, rep: int,
                      env_value: str | None) -> dict:
    """Load one clean-series record with full identity validation."""
    check_env_label(env_value, path)
    if env_value != label:
        raise Fail(f"{path}: {LABEL_ENV}={env_value!r} != label {label!r}")
    rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
    if not isinstance(rec, dict):
        raise Fail(f"{path}: record is not a JSON object")
    check_injected_keys(rec, label, rep, path)
    if rec.get("scenario") != scenario:
        raise Fail(f"{path}: scenario mismatch: {rec.get('scenario')!r} "
                   f"!= {scenario!r}")
    want_arm = BASE_ARM[label]
    if rec.get("arm") != want_arm:
        raise Fail(f"{path}: arm mismatch: {rec.get('arm')!r} != "
                   f"{want_arm!r}")
    if rec.get("scale") is None:
        raise Fail(f"{path}: scale field missing")
    for key in ("ns_per_op", "peak_rss", "checksum", "seed"):
        if rec.get(key) is None:
            raise Fail(f"{path}: required clean-series key {key!r} missing")
    if not isinstance(rec["peak_rss"], int) or isinstance(
            rec["peak_rss"], bool) or rec["peak_rss"] <= 0:
        raise Fail(f"{path}: peak_rss must be a positive integer in BYTES, "
                   f"got {rec['peak_rss']!r}")
    if "phase_deltas" in rec:
        raise Fail(f"{path}: clean-series record must NOT carry "
                   "phase_deltas (clean build is diagnostic-free)")
    return rec


# --- Diagnostic window extraction ------------------------------------------


def diag_windows(rec: dict, path: str) -> str:
    """Report the availability of diagnostic timing/rusage windows.

    FAIL-CLOSED / TRUTHFUL: the landed judge does NOT supply the P429
    alloc/write/free windows — `phase_diag.rs` labels grow64/growmix-style
    boundaries and only supports grow64/growmix/regrow/wild/phase, so it
    never runs for `large_dense`/`large`. This function therefore NEVER
    parses phase boundaries or invents windows:

    - a root `phase_diag` key is rejected as an unexpected schema;
    - `phase_deltas`, if present, is NOT interpreted as P429 windows
      (its growmix labels are a different diagnostic series);
    - the return value is always DIAG_WINDOWS_STATUS ("unavailable").

    The reducer propagates "unavailable" as unknown — the slot cannot
    yield valid decision data until the p468-owned judge integration
    supplies these diagnostics (arm.rs/dispatch.rs cannot append output
    keys or add phase hooks).
    """
    if "phase_diag" in rec:
        raise Fail(f"{path}: unexpected root key 'phase_diag' (the slot "
                   "does not parse any phase-diagnostic object)")
    return DIAG_WINDOWS_STATUS


# --- Activation oracles (both fail closed) ---------------------------------


def prefault_oracle(rec: dict, what: str) -> dict:
    """Prefault mechanism-activation oracle: FAIL CLOSED.

    Requires the diagnostic root object `prefault_activation` with keys
    {eligible_fresh_ranges, populate_write_ranges, populate_write_bytes,
    expected_populate_write_bytes, populate_write_refusals}. PASS iff:
      successful POPULATE_WRITE count == eligible fresh ranges AND > 0,
      bytes equal expected exactly, refusal count == 0.
    The OFF arm (sefer / sefer_off_control / default) must report 0 calls.
    """
    act = rec.get("prefault_activation")
    if not isinstance(act, dict):
        raise Fail(f"{what}: prefault_activation object missing (oracle "
                   "fails closed)")
    need = {"eligible_fresh_ranges", "populate_write_ranges",
            "populate_write_bytes", "expected_populate_write_bytes",
            "populate_write_refusals"}
    if set(act.keys()) != need:
        raise Fail(f"{what}: prefault_activation keys {sorted(act.keys())} "
                   f"!= {sorted(need)}")
    for k in need:
        v = act[k]
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Fail(f"{what}: prefault_activation.{k} must be a "
                       f"non-negative integer, got {v!r}")
    return act


def prefault_oracle_on(rec: dict, what: str) -> None:
    act = prefault_oracle(rec, what)
    if act["populate_write_ranges"] != act["eligible_fresh_ranges"]:
        raise Fail(f"{what}: prefault ON: populate_write_ranges "
                   f"({act['populate_write_ranges']}) != eligible fresh "
                   f"ranges ({act['eligible_fresh_ranges']})")
    if act["populate_write_ranges"] <= 0:
        raise Fail(f"{what}: prefault ON: populate_write_ranges must be > 0")
    if act["populate_write_bytes"] != act["expected_populate_write_bytes"]:
        raise Fail(f"{what}: prefault ON: bytes "
                   f"({act['populate_write_bytes']}) != expected exactly "
                   f"({act['expected_populate_write_bytes']})")
    if act["populate_write_refusals"] != 0:
        raise Fail(f"{what}: prefault ON: refusal count "
                   f"{act['populate_write_refusals']} != 0")


def prefault_oracle_off(rec: dict, what: str) -> None:
    act = prefault_oracle(rec, what)
    if act["populate_write_ranges"] != 0:
        raise Fail(f"{what}: prefault OFF arm must report 0 populate-write "
                   f"calls, got {act['populate_write_ranges']}")


def prefix_oracle(rec: dict, what: str) -> dict:
    """Prefix mechanism-activation oracle object; FAIL CLOSED on shape."""
    act = rec.get("prefer_prefix_activation")
    if not isinstance(act, dict):
        raise Fail(f"{what}: prefer_prefix_activation object ABSENT or not "
                   "an object (the current judge does not emit activation "
                   "diagnostics; the oracle fails closed)")
    need = {"lookup_hits", "independent_hit_counter", "altered_selections"}
    if set(act.keys()) != need:
        raise Fail(f"{what}: prefer_prefix_activation keys "
                   f"{sorted(act.keys())} != {sorted(need)}")
    for k in need:
        v = act[k]
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Fail(f"{what}: prefer_prefix_activation.{k} must be a "
                       f"non-negative integer, got {v!r}")
    return act


def prefix_oracle_on(rec: dict, what: str, dense: bool) -> None:
    act = prefix_oracle(rec, what)
    if act["lookup_hits"] != act["independent_hit_counter"]:
        raise Fail(f"{what}: prefix ON: independent hit counter "
                   f"({act['independent_hit_counter']}) does not match "
                   f"lookup_hits ({act['lookup_hits']})")
    if dense and act["altered_selections"] <= 0:
        raise Fail(f"{what}: prefix ON dense: altered-selection count must "
                   "be > 0")


def prefix_oracle_off(rec: dict, what: str) -> None:
    act = prefix_oracle(rec, what)
    if act["altered_selections"] != 0:
        raise Fail(f"{what}: prefix OFF control must report zero "
                   f"altered selections, got {act['altered_selections']}")


def oracle_status(rec: dict) -> str:
    """Report the ACTUAL activation-diagnostic availability of a record:

    - "absent"  : the judge emitted NO activation objects (the landed
      judge does NOT emit `prefault_activation` /
      `prefer_prefix_activation`; no judge file outside arm.rs/dispatch.rs
      may be edited by this task). This INVALIDATES the corresponding
      lever family (UNKNOWN) - it is never treated as a passing oracle.
    - "present" : the object exists and is dict-shaped (further validity
      is decided by the fail-closed oracle predicates).
    """
    pf = rec.get("prefault_activation")
    pp = rec.get("prefer_prefix_activation")
    if not isinstance(pf, dict) and not isinstance(pp, dict):
        return "absent"
    return "present"


def oracle_check(rec: dict, scenario: str, what: str) -> str:
    """Route a diagnostic record through the oracle for its slot_arm.

    ABSENT activation objects are REPORTED (return value "absent") and
    invalidated downstream - the predicates cannot be evaluated against
    objects the judge does not emit, so they are never silently passed.
    PRESENT objects go through the full fail-closed predicates (any
    shape/counter violation raises Fail). The reducer forces every
    dependent lever family verdict to UNKNOWN when the status is
    "absent" or the predicates failed.
    """
    dense = scenario == "large_dense"
    label = rec["slot_arm"]
    status = oracle_status(rec)
    if status == "absent":
        return "absent"
    # Prefault oracle: ON arm must satisfy the full fail-closed predicate;
    # the plain baseline arms must report 0 populate-write calls.
    if label == "sefer_prefault":
        prefault_oracle_on(rec, what)
    elif label in ("sefer", "sefer_off_control"):
        prefault_oracle_off(rec, what)
    # Prefix oracle: ON dense requires altered selections > 0 with the
    # independent hit counter matching; OFF arms expect zero alterations.
    if label == "sefer_prefer_prefix":
        prefix_oracle_on(rec, what, dense)
    elif label in ("sefer", "sefer_off_control"):
        prefix_oracle_off(rec, what)
    return status


# --- Memory rule -----------------------------------------------------------


def rss_mib(peak_rss_bytes: int, what: str) -> float:
    if isinstance(peak_rss_bytes, bool) or not isinstance(peak_rss_bytes,
                                                          int) \
            or peak_rss_bytes <= 0:
        raise Fail(f"{what}: peak_rss must be positive BYTES, "
                   f"got {peak_rss_bytes!r}")
    return peak_rss_bytes / 1048576.0  # divide ONCE


def rss_rule_blocked(on_med_mib: float, off_med_mib: float) -> bool:
    """Preregistered: a cell exceeding BOTH 1.10x AND +64 MiB vs OFF blocks
    any recommendation."""
    return (on_med_mib > off_med_mib * RSS_RATIO_RULE
            and on_med_mib - off_med_mib > RSS_DELTA_MIB)


# --- Reducer summary --------------------------------------------------------


def reduce_clean(outdir: str, scenario: str) -> dict:
    """Preregistered clean-series decision summary (NO recommendation).

    For each lever (sefer_prefault, sefer_prefer_prefix), the paired ON/OFF
    ns_per_op series over the {CLEAN_REPS} reps gives a two-sided t on logs,
    df={DF}. Verbatim criteria:
      upper 95% CI <= 0.95 AND significant => >=5% win
      lower CI > 0.95 => reject the >=5% win
      CI crossing, invalid OFF control, or oracle failure => unknown
    Parity: claimed ONLY if the upper CI of ON/mi is <= 1.10 (the ON/OFF
    CI is NOT part of the parity condition; the OFF control is a separate
    [0.98, 1.02] band). Sparse control: lever harms sparse unless ON/OFF
    upper CI <= 1.00.
    """
    off = []
    ctrl = []
    lever = {lab: [] for lab in LEVER_PAIRS}
    mi = []
    for rep in range(1, CLEAN_REPS + 1):
        recs = {}
        for label in CLEAN_LABELS:
            path = os.path.join(outdir, f"clean_{scenario}_{label}_"
                                        f"rep{rep}.json")
            recs[label] = load_clean_record(path, scenario, label, rep,
                                            env_value=label)
        off.append(recs["sefer"]["ns_per_op"])
        ctrl.append(recs[OFF_CONTROL_LABEL]["ns_per_op"])
        for lab in lever:
            lever[lab].append(recs[lab]["ns_per_op"])
        mi.append(recs["mi"]["ns_per_op"])
    summary: dict = {"scenario": scenario, "families": {},
                     "off_control": None, "memory": None}
    for lab, nums in lever.items():
        st = paired_stats(nums, off, f"{scenario}:{lab}/sefer")
        verdict = "unknown"
        if st["ci_lo"] > REJECT_FLOOR:
            verdict = "reject_5pct_win"
        elif st["ci_hi"] <= WIN_CEIL:
            verdict = "win_5pct"
        parity = None
        st_mi = paired_stats(nums, mi, f"{scenario}:{lab}/mi")
        parity = True if st_mi["ci_hi"] <= PARITY_CEIL else None
        fam = {"stats": {k: st[k] for k in
                         ("geomean", "ci_lo", "ci_hi", "median")},
               "verdict_5pct": verdict,
               "parity_vs_mi": parity,
               "sparse_harm": (None if scenario != "large" else
                               st["ci_hi"] > SPARSE_HARM_CEIL)}
        summary["families"][lab] = fam
    # Activation-diagnostic status AND diagnostic-window availability from
    # the DIAGNOSTIC series (six labels, DIAG_REPS rotated repeats).
    # "absent" activation objects (the current judge emits none) or
    # UNAVAILABLE windows (phase_diag.rs has no large_dense/large phase
    # points) force EVERY lever family verdict to UNKNOWN and the summary
    # to unusable — never silently passed, never invented.
    diag_status = {}
    windows = set()
    for lab in CLEAN_LABELS:
        statuses = set()
        for rep in range(1, diag_reps_for(scenario) + 1):
            dpath = os.path.join(outdir, f"diag_{scenario}_{lab}_"
                                         f"rep{rep}.json")
            if not os.path.exists(dpath):
                statuses.add("missing_diag_record")
                windows.add("missing_diag_record")
                continue
            drec = strict_json_loads(open(dpath, encoding="utf-8").read(),
                                     dpath)
            check_injected_keys(drec, lab, rep, dpath)
            statuses.add(oracle_status(drec))
            windows.add(diag_windows(drec, dpath))
        diag_status[lab] = sorted(statuses)
    summary["oracle_status"] = diag_status
    summary["diag_windows"] = sorted(windows)
    absent = any("absent" in v for v in diag_status.values()) or \
        any("missing_diag_record" in v for v in diag_status.values()) or \
        DIAG_WINDOWS_STATUS in windows or \
        "missing_diag_record" in windows
    if absent:
        for lab, fam in summary["families"].items():
            fam["verdict_5pct"] = "unknown"
            fam["invalidation"] = ("activation diagnostics ABSENT from the "
                                   "judge output (no judge file outside "
                                   "arm.rs/dispatch.rs may emit them) and/or "
                                   "diagnostic timing windows UNAVAILABLE "
                                   "(phase_diag.rs has no alloc/write/free "
                                   "phase points for large_dense/large); "
                                   "family is UNKNOWN, never a win")
    summary["usable_for_decision"] = not absent
    # OFF-control validity: OFF-control/OFF CI must be entirely [0.98, 1.02].
    stc = paired_stats(ctrl, off, f"{scenario}:{OFF_CONTROL_LABEL}/sefer")
    ok = stc["ci_lo"] >= OFF_CTRL_BAND[0] and stc["ci_hi"] <= OFF_CTRL_BAND[1]
    summary["off_control"] = {"ci_lo": stc["ci_lo"], "ci_hi": stc["ci_hi"],
                              "valid": ok}
    if not ok:
        for fam in summary["families"].values():
            fam["verdict_5pct"] = "unknown"
    # Median peak RSS memory rule (bytes -> MiB once) vs OFF.
    on_med = {}
    off_med = None
    for label in CLEAN_LABELS:
        vals = [rss_mib(load_clean_record(
            os.path.join(outdir, f"clean_{scenario}_{label}_rep{r}.json"),
            scenario, label, r, env_value=label)["peak_rss"],
            f"{scenario}:{label}") for r in range(1, CLEAN_REPS + 1)]
        med = statistics.median(vals)
        if label == "sefer":
            off_med = med
        elif label in LEVER_PAIRS:
            on_med[label] = med
    summary["memory"] = {lab: {"median_rss_mib": m,
                               "blocks_recommendation":
                                   rss_rule_blocked(m, off_med)}
                         for lab, m in on_med.items()}
    return summary


def diag_reps_for(scenario: str) -> int:
    return DIAG_REPS


def reduce_diag(outdir: str, scenario: str) -> dict:
    """Diagnostic-series check: activation-oracle status + window
    availability over the SAME six labels as the clean series, DIAG_REPS
    rotated repeats per scenario. Diagnostic timing/rusage windows are
    UNAVAILABLE in the landed judge (reported as such, never parsed or
    invented); records whose activation objects are absent get
    oracle_status="absent" (reported, invalidated downstream) — never
    silently passed."""
    reps = DIAG_REPS
    labels = CLEAN_LABELS
    out = {"scenario": scenario, "diag_windows": DIAG_WINDOWS_STATUS,
           "reps": []}
    for rep in range(1, reps + 1):
        for label in labels:
            path = os.path.join(outdir, f"diag_{scenario}_{label}_"
                                        f"rep{rep}.json")
            rec = strict_json_loads(open(path, encoding="utf-8").read(),
                                    path)
            check_injected_keys(rec, label, rep, path)
            if rec.get("scenario") != scenario:
                raise Fail(f"{path}: scenario mismatch")
            windows = diag_windows(rec, path)
            status = None
            if label not in ("mi", "sys"):
                status = oracle_check(rec, scenario, path)
            out["reps"].append({"rep": rep, "slot_arm": label,
                                "oracle_status": status,
                                "diag_windows": windows,
                                "ok": True})
    return out


def collect(outdir: str, scenario: str) -> int:
    """Extract the single JSON line from each judge .stdout file (RESULT
    lines may precede it) into <name>.json, injecting rep/slot_arm NEW
    keys. Env label identity is validated per file (absent != empty)."""
    for rep in range(1, CLEAN_REPS + 1):
        for label in CLEAN_LABELS:
            src = os.path.join(outdir, f"clean_{scenario}_{label}_"
                                        f"rep{rep}.stdout")
            dst = src[:-len(".stdout")] + ".json"
            rec = parse_judge_stdout(open(src, encoding="utf-8").read(), src)
            inject_slot_keys(rec, label, rep, src)
            with open(dst, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(rec, fh, separators=(",", ":"))
                fh.write("\n")
    reps = DIAG_REPS
    labels = CLEAN_LABELS
    for rep in range(1, reps + 1):
        for label in labels:
            src = os.path.join(outdir, f"diag_{scenario}_{label}_"
                                        f"rep{rep}.stdout")
            dst = src[:-len(".stdout")] + ".json"
            rec = parse_judge_stdout(open(src, encoding="utf-8").read(), src)
            inject_slot_keys(rec, label, rep, src)
            with open(dst, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(rec, fh, separators=(",", ":"))
                fh.write("\n")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] not in ("collect", "reduce", "oracle"):
        print("usage: p429_slot_tools.py collect|reduce|oracle <scenario> "
              "<outdir>", file=sys.stderr)
        return 2
    cmd, scenario, outdir = argv[1], argv[2], argv[3]
    try:
        if scenario not in SCENARIOS:
            raise Fail(f"unknown scenario {scenario!r}")
        if cmd == "collect":
            collect(outdir, scenario)
            print(f"collected {scenario}")
            return 0
        if cmd == "reduce":
            print(json.dumps(reduce_clean(outdir, scenario), indent=2,
                             default=str))
        else:
            print(json.dumps(reduce_diag(outdir, scenario), indent=2,
                             default=str))
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
