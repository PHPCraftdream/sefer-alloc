#!/usr/bin/env python3
"""P624 per-class coverage planner / estimator (task #547).

Plans coverage over the already collected P624 task artifacts ONLY; this
script never dispatches, never runs a binary and never measures. Standard
library only. Run with `python -B -I -X utf8`.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2, sections 2.3/2.7). Target classes = the 6 classes observed in
the 21 archived tasks; n_min = 3 valid tasks per class; maximum M = 60
dispatches (one dispatch = one workflow run = 2 jobs/tasks: warm W, repeat
R); stop early when every target class has >= n_min valid tasks.

CLI:
  --results DIR     results package (default docs/perf/p624/results)
  --plan-file FILE  plan path (default <results>/plan.txt)
  --dispatches N    override counted dispatches used (default: unique run_id
                    values in the manifest tasks)
  --write-plan      write the deterministic plan text (LF) and print it
  --check           verify package, recompute plan; require --plan-file exact
                    byte match (no CR) and print the plan + PASS line
  --selftest        synthetic/temp checks plus committed fixture read-only
                    assertions; prints a PASS line
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


CORE = _load("p624_slot_core", HERE / "p624_slot_core.py")
STRATA = _load("p624_strata", HERE / "p624_strata.py")
PACK = _load("p624_pack_results", HERE / "p624_pack_results.py")

DEFAULT_RESULTS = HERE / "results"
Fail = CORE.Fail
fail = CORE.fail


def load_tasks_from_results(results_dir):
    """Verify package, extract to temp, load every manifest task via
    strata.load_task (job warm -> W, repeat -> R, reps=core.REPS) and count
    dispatches used = unique manifest run_id values."""
    results = pathlib.Path(results_dir)
    with tempfile.TemporaryDirectory(prefix="p624_plan_") as tmp:
        pkg = PACK.load_package(results, tmp)
        man = pkg["manifest"]
        tasks = []
        for mt in pkg["tasks"]:
            side = "W" if mt["job"] == "warm" else "R"
            task = STRATA.load_task(
                mt["extract_dir"], side, CORE.REPS, run_id=mt["run_id"],
                run_attempt=mt["run_attempt"], job=mt["job"], task_id=mt["task_id"],
            )
            task["run_id"] = mt["run_id"]
            task["run_attempt"] = mt["run_attempt"]
            task["run_label"] = mt["run_label"]
            task["job"] = mt["job"]
            task["manifest_class_key"] = mt["class_key"]
            task["class_scope"] = mt["class_scope"]
            tasks.append(task)
        counted = len({int(mt["run_id"]) for mt in man["tasks"]})
    return man, tasks, counted


def class_plan_row(class_key, tasks):
    row = STRATA.evaluate_class(class_key, tasks, CORE.REPS)
    seen = row["seen_tasks"]
    valid = row["valid_tasks"]
    w_valid = row["w_valid"]
    r_valid = row["r_valid"]
    reached = valid >= CORE.N_MIN
    if seen == 0:
        status = "not observed"
        deficit = CORE.N_MIN
    elif not reached:
        status = "missing n_min"
        deficit = CORE.N_MIN - valid
    else:
        status = "reached n_min"
        deficit = 0
    if row["letter"] is not None:
        letter_text = "letter=%s" % row["letter"]
    else:
        detail = row["detail"] or row["status"]
        letter_text = "no letter yet: %s (%s)" % (row["status"], detail)
    return {
        "class_key": class_key,
        "is_target": class_key in CORE.TARGET_CLASSES,
        "seen_tasks": seen,
        "valid_tasks": valid,
        "void_tasks": row["void_tasks"],
        "w_valid": w_valid,
        "r_valid": r_valid,
        "reached": reached,
        "status": status,
        "deficit": deficit,
        "letter": row["letter"],
        "letter_text": letter_text,
        "detail": row["detail"],
    }


def compute_plan(tasks, used):
    """Deterministic plan dict + text from already loaded task rows."""
    used = int(used)
    remaining = max(0, CORE.M_MAX - used)
    total = len(tasks)
    valid_total = sum(1 for t in tasks if t.get("status") == "VALID")
    void_total = total - valid_total
    lines = [
        "P624 coverage plan: dispatches used=%d/%d, remaining=%d; tasks=%d, valid=%d, void=%d"
        % (used, CORE.M_MAX, remaining, total, valid_total, void_total)
    ]
    target_rows = [class_plan_row(c, tasks) for c in CORE.TARGET_CLASSES]
    reached_count = sum(1 for r in target_rows if r["reached"])
    lines.append("target classes: reached n_min=%d: %d/%d"
                 % (CORE.N_MIN, reached_count, len(target_rows)))
    for r in target_rows:
        note = ""
        if r["reached"] and (r["w_valid"] == 0 or r["r_valid"] == 0):
            note = ("; note: letter still blocked (>= 1 valid Job W and >= 1 valid "
                    "Job R task required)")
        lines.append(
            "- class: %s; status: %s; valid=%d/%d; deficit=%d; W valid=%d; R valid=%d; %s%s"
            % (r["class_key"], r["status"], r["valid_tasks"], CORE.N_MIN,
               r["deficit"], r["w_valid"], r["r_valid"], r["letter_text"], note)
        )
    observed = sorted({
        t.get("class_key") for t in tasks
        if t.get("class_key") is not None and t.get("class_key") not in CORE.TARGET_CLASSES
    })
    other_rows = [class_plan_row(c, tasks) for c in observed]
    if other_rows:
        lines.append("other observed non-target classes: %d" % len(other_rows))
        for r in other_rows:
            lines.append(
                "- class: %s; target: no; status: %s; valid=%d/%d; deficit=%d; "
                "W valid=%d; R valid=%d; %s"
                % (r["class_key"], r["status"], r["valid_tasks"], CORE.N_MIN,
                   r["deficit"], r["w_valid"], r["r_valid"], r["letter_text"])
            )
    else:
        lines.append("other observed non-target classes: none")
    if reached_count == len(CORE.TARGET_CLASSES):
        lines.append("STOP: all %d target classes reached n_min=%d (early stop)"
                     % (len(CORE.TARGET_CLASSES), CORE.N_MIN))
    elif remaining == 0:
        lines.append("STOP: M=%d dispatch cap reached; uncovered classes stay missing/not observed"
                     % CORE.M_MAX)
    else:
        lines.append(
            "CONTINUE: dispatch more; remaining=%d (cap M=%d; stop early when every "
            "target class has >= n_min=%d valid tasks)"
            % (remaining, CORE.M_MAX, CORE.N_MIN)
        )
    return {
        "text": "\n".join(lines) + "\n",
        "used": used,
        "remaining": remaining,
        "reached": reached_count,
        "total_targets": len(target_rows),
        "tasks": total,
        "valid": valid_total,
        "void": void_total,
        "target_rows": target_rows,
        "other_rows": other_rows,
    }


def plan_from_results(results_dir, dispatches_override=None):
    _man, tasks, counted = load_tasks_from_results(results_dir)
    used = dispatches_override if dispatches_override is not None else counted
    if used < 0:
        fail("--dispatches must be >= 0, got %d" % used)
    return compute_plan(tasks, used)


def check_plan(results_dir, plan_file, dispatches_override=None):
    plan = plan_from_results(results_dir, dispatches_override)
    p = pathlib.Path(plan_file)
    if not p.is_file():
        fail("--check: plan file not found: %s" % plan_file)
    raw = p.read_bytes()
    if b"\r" in raw:
        fail("--check: CR byte in plan file %s" % p.name)
    if raw != plan["text"].encode("utf-8"):
        fail("--check: plan file %s differs from the recomputed plan" % p.name)
    sys.stdout.write(plan["text"])
    print("P624 coverage plan check: PASS (%s matches; used=%d/%d, remaining=%d, reached=%d/%d)"
          % (p.name, plan["used"], CORE.M_MAX, plan["remaining"],
             plan["reached"], plan["total_targets"]))
    return 0


def write_plan(results_dir, plan_file, dispatches_override=None):
    plan = plan_from_results(results_dir, dispatches_override)
    p = pathlib.Path(plan_file)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = plan["text"].encode("utf-8")
    if b"\r" in data:
        fail("generated plan text contains a CR byte")
    p.write_bytes(data)
    sys.stdout.write(plan["text"])
    return 0


_MK_RUN_SEQ = [0]


def _mk_task(task_id, side, status, class_key, reason="", run_id=None, run_attempt=1, job=None):
    if job is None:
        job = "warm" if side == "W" else "repeat"
    if run_id is None:
        _MK_RUN_SEQ[0] += 1
        run_id = _MK_RUN_SEQ[0]
    return {
        "task_id": task_id,
        "side": side,
        "job": job,
        "run_id": run_id,
        "run_attempt": run_attempt,
        "status": status,
        "class_key": class_key,
        "reason": reason,
        "records": None,
        "by": None,
    }


def _expect_fail(label, fn):
    try:
        fn()
    except (Exception, SystemExit):
        return
    fail("selftest: %s did not fail closed" % label)


def cmd_selftest():
    targets = CORE.TARGET_CLASSES
    # 1. all not observed: 0 dispatches used -> CONTINUE remaining 60.
    p0 = compute_plan([], 0)
    if "dispatches used=0/60, remaining=60; tasks=0, valid=0, void=0" not in p0["text"]:
        fail("selftest: all-not-observed header wrong: %r" % p0["text"])
    if "target classes: reached n_min=3: 0/6" not in p0["text"]:
        fail("selftest: all-not-observed reached count wrong")
    if "CONTINUE: dispatch more; remaining=60 (cap M=60; stop early when every target class has >= n_min=3 valid tasks)" not in p0["text"]:
        fail("selftest: all-not-observed must CONTINUE with remaining=60")
    for row in p0["target_rows"]:
        if row["status"] != "not observed" or row["deficit"] != 3:
            fail("selftest: unobserved target row wrong: %r" % row)

    # 2. all 6 reached: used 9 -> STOP early, remaining 51.
    reached_tasks = []
    idx = 0
    for cls in targets:
        for _ in range(CORE.N_MIN):
            idx += 1
            reached_tasks.append(_mk_task("rt%d" % idx, "W", "VALID", cls))
    p_reached = compute_plan(reached_tasks, 9)
    if p_reached["reached"] != 6 or p_reached["remaining"] != 51:
        fail("selftest: all-reached arithmetic wrong: %r" % p_reached)
    if "dispatches used=9/60, remaining=51" not in p_reached["text"]:
        fail("selftest: all-reached header wrong")
    if "STOP: all 6 target classes reached n_min=3 (early stop)" not in p_reached["text"]:
        fail("selftest: all-reached must STOP early")
    if p_reached["target_rows"][0]["status"] != "reached n_min":
        fail("selftest: all-reached target status wrong")

    # 3. used=60 with a missing class -> STOP cap.
    partial_tasks = []
    idx = 0
    for cls in targets[:-1]:
        for _ in range(CORE.N_MIN):
            idx += 1
            partial_tasks.append(_mk_task("pt%d" % idx, "W", "VALID", cls))
    p_cap = compute_plan(partial_tasks, CORE.M_MAX)
    if p_cap["remaining"] != 0 or p_cap["reached"] != 5:
        fail("selftest: cap arithmetic wrong")
    if "STOP: M=60 dispatch cap reached; uncovered classes stay missing/not observed" not in p_cap["text"]:
        fail("selftest: used=60 with missing class must STOP on cap")
    if p_cap["target_rows"][-1]["status"] != "not observed":
        fail("selftest: missing class must stay not observed")

    # 4. used>60 clamps remaining to 0.
    p_over = compute_plan(partial_tasks, CORE.M_MAX + 5)
    if p_over["remaining"] != 0:
        fail("selftest: used>60 must clamp remaining to 0")
    if "dispatches used=65/60, remaining=0" not in p_over["text"]:
        fail("selftest: used>60 header wrong")
    if "STOP: M=60 dispatch cap reached" not in p_over["text"]:
        fail("selftest: used>60 with missing class must STOP on cap")

    # 5. deficit arithmetic.
    deficit_tasks = [
        _mk_task("d1", "W", "VALID", targets[0]),
        _mk_task("d2", "W", "VALID", targets[0]),
        _mk_task("d3", "W", "VALID", targets[1]),
    ]
    p_def = compute_plan(deficit_tasks, 1)
    rows = {r["class_key"]: r for r in p_def["target_rows"]}
    if rows[targets[0]]["deficit"] != 1 or rows[targets[0]]["status"] != "missing n_min":
        fail("selftest: deficit arithmetic wrong for 2/3 class")
    if rows[targets[1]]["deficit"] != 2 or rows[targets[1]]["status"] != "missing n_min":
        fail("selftest: deficit arithmetic wrong for 1/3 class")
    for cls in targets[2:]:
        if rows[cls]["deficit"] != 3 or rows[cls]["status"] != "not observed":
            fail("selftest: deficit arithmetic wrong for unobserved class %s" % cls)

    # 6. non-target observed class is reported.
    other_cls = "Custom Synthetic CPU 42"
    other_tasks = [_mk_task("o1", "W", "VALID", other_cls)]
    p_other = compute_plan(other_tasks, 1)
    if "other observed non-target classes: 1" not in p_other["text"]:
        fail("selftest: non-target observed class count missing")
    if other_cls not in p_other["text"] or "target: no" not in p_other["text"]:
        fail("selftest: non-target observed class row missing")
    if p_other["reached"] != 0:
        fail("selftest: non-target observed class must not count as target reached")

    # 7. committed fixture results read-only: expected plan and exact plan.txt.
    fixtures_results = HERE / "fixtures" / "results"
    PACK.verify_package(fixtures_results)
    plan = plan_from_results(fixtures_results)
    text = plan["text"]
    if (plan["used"], plan["remaining"], plan["reached"]) != (7, 53, 3):
        fail("selftest: fixture plan counters wrong: used=%r remaining=%r reached=%r"
             % (plan["used"], plan["remaining"], plan["reached"]))
    required_lines = [
        "P624 coverage plan: dispatches used=7/60, remaining=53; tasks=14, valid=13, void=1",
        "target classes: reached n_min=3: 3/6",
        "- class: INTEL(R) XEON(R) PLATINUM 8573C; status: reached n_min; "
        "valid=3/3; deficit=0; W valid=2; R valid=1; letter=Y",
        "- class: AMD EPYC 7763 64-Core Processor; status: reached n_min; "
        "valid=3/3; deficit=0; W valid=1; R valid=2; letter=X",
        "- class: AMD EPYC 9V74 80-Core Processor; status: reached n_min; "
        "valid=4/3; deficit=0; W valid=2; R valid=2; letter=X",
        "- class: Intel(R) Xeon(R) 6973P-C; status: missing n_min; "
        "valid=2/3; deficit=1; W valid=0; R valid=2; no letter yet: insufficient data",
        "- class: AMD EPYC 9V45 96-Core Processor; status: missing n_min; "
        "valid=1/3; deficit=2; W valid=1; R valid=0; no letter yet: insufficient data",
        "- class: Intel(R) Xeon(R) 6975P-C; status: not observed; "
        "valid=0/3; deficit=3; W valid=0; R valid=0; no letter yet: not observed",
        "other observed non-target classes: none",
        "CONTINUE: dispatch more; remaining=53 (cap M=60; stop early when every "
        "target class has >= n_min=3 valid tasks)",
    ]
    for line in required_lines:
        if line not in text:
            fail("selftest: fixture plan missing expected line: %r" % line)
    with contextlib.redirect_stdout(io.StringIO()):
        rc = check_plan(fixtures_results, fixtures_results / "plan.txt")
    if rc != 0:
        fail("selftest: fixture plan.txt --check did not return 0")

    # 8. mutation of plan file fails --check.
    with tempfile.TemporaryDirectory(prefix="p624_plan_selftest_") as tmp:
        mutated = pathlib.Path(tmp) / "plan.txt"
        mutated.write_bytes((text + "MUTATED\n").encode("utf-8"))
        _expect_fail("mutated plan file --check",
                     lambda: check_plan(fixtures_results, mutated))
        cr_plan = pathlib.Path(tmp) / "cr-plan.txt"
        cr_plan.write_bytes(text.replace("\n", "\r\n", 1).encode("utf-8"))
        _expect_fail("CR plan file --check",
                     lambda: check_plan(fixtures_results, cr_plan))
        missing = pathlib.Path(tmp) / "missing-plan.txt"
        _expect_fail("missing plan file --check",
                     lambda: check_plan(fixtures_results, missing))

    # 9. mutating fixture manifest task order fails verification/--check.
    with tempfile.TemporaryDirectory(prefix="p624_plan_order_") as tmp_s:
        mutated = pathlib.Path(tmp_s) / "results"
        shutil.copytree(fixtures_results, mutated)
        mp = mutated / PACK.MANIFEST_NAME
        obj = json.loads(mp.read_text(encoding="utf-8"))
        obj["tasks"][0], obj["tasks"][1] = obj["tasks"][1], obj["tasks"][0]
        mp.write_bytes((json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8"))
        try:
            PACK.verify_package(mutated)
        except SystemExit as exc:
            if "chronological order" not in str(exc):
                fail("selftest: mutated manifest order wrong failure: %s" % exc)
        else:
            fail("selftest: mutated manifest task order was not rejected by verify")
        _expect_fail("plan_from_results mutated order", lambda: plan_from_results(mutated))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = main(["--check", "--results", str(mutated)])
        if rc == 0 or "chronological order" not in err.getvalue():
            fail("selftest: planner --check did not fail closed on mutated manifest order (rc=%r)" % rc)

    print("p624_coverage_plan --selftest: PASS (all-not-observed CONTINUE remaining=60; "
          "all 6 reached STOP early used=9 remaining=51; used=60 missing class STOP cap; "
          "used=65 clamps remaining=0; deficit arithmetic; non-target observed class; "
          "committed fixture plan 7 dispatches remaining=53 reached 3/6 "
          "9V74=X,8573C=Y,7763=X,6973P-C insufficient W=0/R=2,9V45 insufficient valid=1,"
          "6975P-C not observed; plan mutation/CR/missing fail; manifest task-order tamper "
          "fails closed; temp/read-only only)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="P624 coverage dispatch plan estimator over collected "
                    "artifacts only (never dispatches/measures)")
    ap.add_argument("--results", default=str(DEFAULT_RESULTS))
    ap.add_argument("--plan-file")
    ap.add_argument("--dispatches", type=int)
    ap.add_argument("--write-plan", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        try:
            return cmd_selftest()
        except (Exception, SystemExit) as exc:
            print("p624_coverage_plan: FAIL: %s" % exc, file=sys.stderr)
            return 1
    results = pathlib.Path(args.results)
    plan_file = pathlib.Path(args.plan_file) if args.plan_file else results / "plan.txt"
    try:
        if args.check:
            return check_plan(results, plan_file, args.dispatches)
        if args.write_plan:
            return write_plan(results, plan_file, args.dispatches)
        plan = plan_from_results(results, args.dispatches)
        sys.stdout.write(plan["text"])
        return 0
    except (Exception, SystemExit) as exc:
        print("p624_coverage_plan: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
