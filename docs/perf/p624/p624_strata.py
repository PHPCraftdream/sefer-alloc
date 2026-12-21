#!/usr/bin/env python3
"""P624 class stratification (task #547): task loading, per-class letters.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2, sections 2.3/2.4/2.6/4). Standard library only; no cargo, no
measurements, no network. Run with `python -B -I -X utf8`.

Rules enforced here:
  - a task is one job archive (Job W or Job R) with its own machine.txt and
    its own normalized CPU class key; missing/unparsed class -> VOID;
  - every letter is computed WITHIN one class only from tasks of that class;
    classes are never pooled;
  - n_min = 3 valid tasks per class (>= 1 valid Job W and >= 1 valid Job R);
  - chronology is independent of caller list order: every task row carries
    run_id (positive int), run_attempt (positive int), job ("warm"|"repeat")
    and side (W for warm, R for repeat); order_tasks sorts by (run_id,
    run_attempt, job rank warm=0 repeat=1, task_id) numerically and fails on
    duplicate (run_id, job) or missing/invalid chronology fields;
  - primary = first valid task of the class on each side in chronological
    order; repeats never replace it;
  - if the primary Job W control anchor fails and fewer than two valid Job W
    repeats of the class exist, the class row stays "insufficient data"
    (repeat allowance unexhausted);
  - D(ii) is a trigger ONLY in class EPYC 9V74 (descriptive-only elsewhere).
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import p624_slot_analysis as analysis  # noqa: E402
import p624_slot_core as core  # noqa: E402
from p624_slot_core import (  # noqa: E402
    GAP_UPPER,
    KERNEL_SHARE_HALF,
    M_MAX,
    N_MIN,
    P609_WARM_CLASS,
    REPS,
    SCENARIO_R,
    SCENARIO_W,
    TARGET_CLASSES,
    ratio_ci,
    tcrit_975,
)


JOBS = ("warm", "repeat")
JOB_RANK = {"warm": 0, "repeat": 1}
JOB_SIDE = {"warm": "W", "repeat": "R"}


def load_task(task_dir, side, reps=REPS, run_id=None, run_attempt=1, job=None, task_id=None):
    """Load and validate one job archive as a task row; never raises on
    archive/oracle failure (status becomes VOID with the reason). Chronology
    metadata: run_id (default 1 for stand-alone loads), run_attempt (default
    1), job (default warm for W, repeat for R) and its side must be consistent
    (warm=W, repeat=R); manifest callers pass the manifest values."""
    if side not in ("W", "R"):
        core.fail(f"load_task: invalid side {side!r} (expected 'W' or 'R')")
    if job is None:
        job = "warm" if side == "W" else "repeat"
    if job not in JOBS:
        core.fail(f"load_task: invalid job {job!r} (expected 'warm' or 'repeat')")
    if JOB_SIDE[job] != side:
        core.fail(f"load_task: job {job!r} is inconsistent with side {side!r} (warm=W, repeat=R)")
    if run_id is None:
        run_id = 1
    for name, value in (("run_id", run_id), ("run_attempt", run_attempt)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            core.fail(f"load_task: {name} must be a positive integer, got {value!r}")
    if task_id is None:
        task_id = Path(task_dir).name
    if not isinstance(task_id, str) or not task_id:
        core.fail(f"load_task: task_id must be a non-empty string, got {task_id!r}")
    d = Path(task_dir)
    scenario = SCENARIO_W if side == "W" else SCENARIO_R
    task = {
        "task_id": task_id,
        "dir": str(d),
        "side": side,
        "job": job,
        "run_id": run_id,
        "run_attempt": run_attempt,
        "scenario": scenario,
        "status": "VOID",
        "reason": "",
        "class_key": None,
        "records": None,
        "by": None,
    }
    try:
        machine_path = d / "machine.txt"
        if not machine_path.is_file():
            core.fail(f"O5r missing {machine_path}")
        class_key = core.parse_machine_class(machine_path.read_text(encoding="utf-8"))
        task["class_key"] = class_key
        raw_path = d / "raw.jsonl"
        if not raw_path.is_file():
            core.fail(f"missing {raw_path}")
        records = core.load_raw(str(raw_path))
        core.validate_records(records, scenario, "timing", reps)
        core.identity_data(str(d), scenario)
        task["records"] = records
        task["by"] = {(r["rep"], r["arm"]): r for r in records}
        task["status"] = "VALID"
        task["reason"] = ""
    except Exception as exc:  # noqa: BLE001  (Fail and any archive/parse error)
        task["status"] = "VOID"
        task["reason"] = str(exc) or type(exc).__name__
    return task


def _task_order_key(task):
    if not isinstance(task, dict):
        core.fail("order_tasks: task row is not an object")
    task_id = task.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        core.fail(f"order_tasks: task has missing/invalid task_id {task_id!r}")
    run_id = task.get("run_id")
    if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id <= 0:
        core.fail(f"order_tasks: task {task_id!r} has missing/invalid run_id {run_id!r} (positive int required)")
    run_attempt = task.get("run_attempt")
    if isinstance(run_attempt, bool) or not isinstance(run_attempt, int) or run_attempt <= 0:
        core.fail(f"order_tasks: task {task_id!r} has missing/invalid run_attempt {run_attempt!r} (positive int required)")
    job = task.get("job")
    if job not in JOB_RANK:
        core.fail(f"order_tasks: task {task_id!r} has missing/invalid job {job!r} (warm|repeat required)")
    side = task.get("side")
    if side != JOB_SIDE[job]:
        core.fail(f"order_tasks: task {task_id!r} side {side!r} inconsistent with job {job!r} (warm=W, repeat=R)")
    return (run_id, run_attempt, JOB_RANK[job], task_id)


def order_tasks(tasks):
    """Return tasks in chronological order (run_id, run_attempt, job warm=0
    repeat=1, task_id); fail closed on missing/invalid chronology fields or
    duplicate (run_id, job)."""
    if not isinstance(tasks, (list, tuple)):
        core.fail("order_tasks: tasks must be a list or tuple")
    keyed, seen = [], set()
    for task in tasks:
        key = _task_order_key(task)
        pair = (key[0], task["job"])
        if pair in seen:
            core.fail(f"order_tasks: duplicate (run_id, job) = {pair!r}")
        seen.add(pair)
        keyed.append((key, task))
    keyed.sort(key=lambda item: item[0])
    return [task for _key, task in keyed]


def _base_row(class_key):
    return {
        "class_key": class_key,
        "is_target": class_key in TARGET_CLASSES,
        "seen_tasks": 0,
        "valid_tasks": 0,
        "void_tasks": 0,
        "w_valid": 0,
        "r_valid": 0,
        "status": "not observed",
        "letter": None,
        "detail": "class not observed",
        "d_ii_scope": "active" if class_key == P609_WARM_CLASS else "descriptive-only",
        "primary_w_id": None,
        "primary_r_id": None,
        "d_flags": None,
        "d_ii_observed": None,
        "prereqs": None,
        "s_state": None,
        "split": None,
        "ratios": {},
        "control": {},
    }


def evaluate_class(class_key, tasks, reps=REPS):
    """Evaluate one class row from the tasks of that class ONLY.

    Does not mutate the input tasks. Tasks are put in chronological order
    (order_tasks) regardless of input list order: the first valid Job W /
    Job R task of the class is the primary; repeats never replace it.
    """
    ordered = order_tasks(tasks)
    row = _base_row(class_key)
    seen = [t for t in ordered if t.get("class_key") == class_key]
    valid = [t for t in seen if t.get("status") == "VALID"]
    w = [t for t in valid if t.get("side") == "W"]
    r = [t for t in valid if t.get("side") == "R"]
    seen_tasks = len(seen)
    valid_tasks = len(valid)
    row["seen_tasks"] = seen_tasks
    row["valid_tasks"] = valid_tasks
    row["void_tasks"] = seen_tasks - valid_tasks
    row["w_valid"] = len(w)
    row["r_valid"] = len(r)

    if seen_tasks == 0:
        row["status"] = "not observed"
        row["letter"] = None
        row["detail"] = "class not observed"
        return row

    if valid_tasks < N_MIN or not w or not r:
        reasons = []
        if valid_tasks < N_MIN:
            reasons.append(f"{valid_tasks} valid task(s) < n_min={N_MIN}")
        if not w:
            reasons.append("no valid Job W task")
        if not r:
            reasons.append("no valid Job R task")
        row["status"] = "insufficient data"
        row["letter"] = None
        row["detail"] = (
            f"class {class_key}: " + "; ".join(reasons)
            + f" (seen={seen_tasks}, valid={valid_tasks}, W={len(w)}, R={len(r)})"
        )
        return row

    primary_w = w[0]
    primary_r = r[0]
    row["primary_w_id"] = primary_w.get("task_id")
    row["primary_r_id"] = primary_r.get("task_id")

    w_anchor = analysis.control_anchor(primary_w["by"], reps)
    if not w_anchor[3] and len(w) - 1 < 2:
        row["status"] = "insufficient data"
        row["letter"] = None
        row["detail"] = (
            "primary Job W anchor outside window with fewer than two valid Job W "
            "repeats in class (repeat allowance unexhausted)"
        )
        row["control"] = {
            "w_point": w_anchor[0],
            "w_lo": w_anchor[1],
            "w_hi": w_anchor[2],
            "w_ok": w_anchor[3],
        }
        return row

    d_eval = analysis.d_evaluation(primary_w["by"], reps, class_key)
    r_anchor_result = analysis.control_anchor(primary_r["by"], reps)
    r_anchor = r_anchor_result[3]
    split = analysis.split_share_ci(analysis.split_share_pairs(primary_r["by"], reps))
    wall_ok, width_ok, _wall_meds, _width, _why = analysis.adequacy_gate(
        primary_r["by"], reps, split
    )
    shape_ok, _shape_why = analysis.regime_shape_gate(primary_w["by"], primary_r["by"], reps)
    tcrit = tcrit_975(reps - 1)
    hm = ratio_ci(primary_r["by"], reps, "sefer_hpbmin1", "mi", tcrit)
    r_residual = hm[2] > GAP_UPPER
    prereqs = (r_anchor, wall_ok, width_ok, shape_ok, r_residual)

    if split[3] and split[1] >= KERNEL_SHARE_HALF:
        s_state = "LOW"
    elif split[3] and split[2] < KERNEL_SHARE_HALF:
        s_state = "HIGH"
    else:
        s_state = "MID"

    if any(d_eval["flags"]):
        letter = "D"
    elif not all(prereqs):
        letter = "Z'"
    elif s_state == "LOW":
        letter = "X"
    elif s_state == "HIGH":
        letter = "Y"
    else:
        letter = "Z'"

    row["status"] = "letter"
    row["letter"] = letter
    row["d_flags"] = tuple(d_eval["flags"])
    row["d_ii_observed"] = d_eval["d_ii_observed"]
    row["prereqs"] = tuple(prereqs)
    row["s_state"] = s_state
    row["split"] = split
    row["ratios"] = {
        "job_w": {
            "sefer_hpbmin1/sefer": ratio_ci(
                primary_w["by"], reps, "sefer_hpbmin1", "sefer", tcrit
            ),
            "sefer_hpbmin1/mi": ratio_ci(
                primary_w["by"], reps, "sefer_hpbmin1", "mi", tcrit
            ),
            "sefer/mi": ratio_ci(primary_w["by"], reps, "sefer", "mi", tcrit),
            "sefer_control/sefer": w_anchor[:3],
        },
        "job_r": {
            "sefer_hpbmin1/mi": hm,
        },
    }
    row["control"] = {
        "w_point": w_anchor[0],
        "w_lo": w_anchor[1],
        "w_hi": w_anchor[2],
        "w_ok": w_anchor[3],
        "r_point": r_anchor_result[0],
        "r_lo": r_anchor_result[1],
        "r_hi": r_anchor_result[2],
        "r_ok": r_anchor_result[3],
    }
    row["detail"] = (
        f"class {class_key}: N_C={valid_tasks} valid tasks (W={len(w)}, R={len(r)}); "
        f"d_flags={tuple(d_eval['flags'])}; prereqs={tuple(prereqs)}; s_state={s_state}"
    )
    return row


def evaluate_tasks(tasks, reps=REPS, target_classes=TARGET_CLASSES):
    """Build class rows for every target class (in TARGET_CLASSES order) plus
    any other observed class sorted; rows for unobserved targets are included
    with status "not observed". Input task order is ignored: tasks are ordered
    chronologically via order_tasks for primary selection and void listing."""
    ordered = order_tasks(tasks)
    targets = list(target_classes)
    observed = {
        t.get("class_key") for t in ordered if t.get("class_key") is not None
    }
    ordered_classes = list(targets)
    for class_key in sorted(observed):
        if class_key not in ordered_classes:
            ordered_classes.append(class_key)
    rows = [evaluate_class(class_key, ordered, reps) for class_key in ordered_classes]
    other_void_tasks = [
        t.get("task_id") for t in ordered if t.get("class_key") is None
    ]
    return {
        "rows": rows,
        "other_void_tasks": other_void_tasks,
        "by_class": {row["class_key"]: row for row in rows},
    }
