#!/usr/bin/env python3
"""P624 slot CLI/validator wrapper and selftest (task #547).

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2). Thin CLI over p624_slot_core / p624_slot_analysis /
p624_strata / p624_slot_fixtures. Standard library only; no cargo, no
measurements, no network. Run with `python -B -I -X utf8`.

Subcommands:
  machine MACHINE_TXT
  validate RAW.jsonl SCENARIO KIND REPS [MACHINE_TXT]
  reduce RAW.jsonl SCENARIO KIND REPS [MACHINE_TXT]
  reduce --both WARM_RAW.jsonl REPEAT_RAW.jsonl REPS [WARM_MACHINE] [REPEAT_MACHINE]
  collect SCENARIO OUTDIR [REPS]
  identity DIR SCENARIO
  gen-fixtures OUTDIR
  --selftest
  --emul
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import p624_slot_analysis as analysis  # noqa: E402
import p624_slot_core as core  # noqa: E402
import p624_slot_fixtures as fixtures  # noqa: E402
import p624_strata as strata  # noqa: E402
import p624_slot_contract as contract  # noqa: E402

Fail = core.Fail
fail = core.fail
REPS = core.REPS
FIXTURE_REPS = fixtures.FIXTURE_REPS
SCENARIO_W = core.SCENARIO_W
SCENARIO_R = core.SCENARIO_R
CLASS_9V74 = core.P609_WARM_CLASS
CLASS_7763 = fixtures.CLASS_7763


# ------------------------------------------------------------------ CLI ops
def read_machine_class(path):
    p = Path(path)
    if not p.is_file():
        fail(f"O5r machine.txt missing: {p}")
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        fail(f"O5r machine.txt unreadable: {p} ({exc})")
    return core.parse_machine_class(text)


def _machine_path(raw, machine_arg):
    return Path(machine_arg) if machine_arg is not None else Path(raw).resolve().parent / "machine.txt"


def run_machine(path):
    print(f"p624 class: {read_machine_class(path)}")


def run_validate(raw, scenario, kind, reps, machine_arg=None):
    mpath = _machine_path(raw, machine_arg)
    read_machine_class(mpath)
    core.validate_file(raw, scenario, kind, reps, machine_path=str(mpath))


def run_reduce(raw, scenario, kind, reps, machine_arg=None):
    mpath = _machine_path(raw, machine_arg)
    class_key = read_machine_class(mpath)
    if kind != "timing":
        fail(f"unknown kind {kind!r}: the P624 slot runs only timing jobs")
    sys.stdout.write(analysis.reduce_single(core.load_raw(raw), scenario, reps, class_key))


def run_reduce_both(warm_raw, repeat_raw, reps, warm_machine=None, repeat_machine=None):
    warm_class = read_machine_class(_machine_path(warm_raw, warm_machine))
    repeat_class = read_machine_class(_machine_path(repeat_raw, repeat_machine))
    sys.stdout.write(
        analysis.reduce_both(
            core.load_raw(warm_raw), core.load_raw(repeat_raw), reps, warm_class, repeat_class
        )
    )


# ------------------------------------------------------ workflow yml contract
SLOT_REQUIRED = contract.SLOT_REQUIRED
check_slot_yml_contract = contract.check_slot_yml_contract


# --------------------------------------------------------------- selftest helpers
def _quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def _fixture_dir(case):
    return _HERE / "fixtures" / "cases" / case


def _read_fixture_case(case):
    base = _fixture_dir(case)
    warm = core.load_raw(str(base / "warm.jsonl"))
    repeat = core.load_raw(str(base / "repeat.jsonl"))
    wc = core.parse_machine_class((base / "warm.machine.txt").read_text(encoding="utf-8"))
    rc = core.parse_machine_class((base / "repeat.machine.txt").read_text(encoding="utf-8"))
    return warm, repeat, wc, rc


def _expect_fail(label, fn):
    try:
        fn()
    except Fail:
        return
    fail(label)


_TASK_RUN_SEQ = [0]


def _task(side, records, class_key, task_id, status="VALID", run_id=None, run_attempt=1, job=None):
    scenario = SCENARIO_W if side == "W" else SCENARIO_R
    if job is None:
        job = "warm" if side == "W" else "repeat"
    if run_id is None:
        _TASK_RUN_SEQ[0] += 1
        run_id = _TASK_RUN_SEQ[0]
    return {
        "task_id": task_id, "side": side, "job": job,
        "run_id": run_id, "run_attempt": run_attempt,
        "scenario": scenario, "status": status,
        "class_key": class_key, "records": records,
        "by": None if records is None else {(r["rep"], r["arm"]): r for r in records},
    }


def _parse_split(text):
    m = re.search(r"- split S point: ([0-9.eE+-]+)", text)
    m2 = re.search(r"- split S 95% bootstrap interval: \[([0-9.eE+-]+); ([0-9.eE+-]+)\]", text)
    if not m or not m2:
        fail("split S line missing from reducer output")
    return float(m.group(1)), float(m2.group(1)), float(m2.group(2))


def _line_starting(text, prefix):
    for line in text.splitlines():
        if line.startswith(prefix):
            return line
    fail(f"reducer output is missing line starting {prefix!r}")


def _side_expected_validation(case, side):
    return {
        "void": {"W": True, "R": False},
        "invalid_v1_schema": {"W": False, "R": True},
        "invalid_fault_decrease": {"W": True, "R": False},
        "invalid_class": {"W": False, "R": False},
    }.get(case, {"W": True, "R": True})[side]


# ------------------------------------------------------------------ selftest
def selftest():
    failures = []
    passed = []

    def check(name, fn):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: {exc}")
        else:
            passed.append(name)

    def pos_constants():
        if (len(core.ARMS), core.REPS, core.REPEAT_CHAINS, fixtures.FIXTURE_REPS) != (5, 80, 1024, 6):
            fail("frozen arm/rep/repeat/fixture constants drifted")
        if core.JOB_OPS != {SCENARIO_W: 18, SCENARIO_R: 18432}:
            fail(f"JOB_OPS drifted: {core.JOB_OPS}")
        if (core.n_steps(SCENARIO_W), core.n_steps(SCENARIO_R)) != (16, 16384):
            fail("n_steps drifted")
        if (core.n_large_steps(SCENARIO_W), core.n_large_steps(SCENARIO_R)) != (5, 5120):
            fail("n_large_steps drifted")
        if (core.WIN_UPPER, core.GAP_UPPER, core.CONTROL_WINDOW, core.KERNEL_SHARE_HALF) != (
            0.90, 1.10, (0.98, 1.02), 0.50
        ):
            fail("frozen decision thresholds drifted")
        if (core.BOOTSTRAP_RESAMPLES, core.BOOTSTRAP_SEED, core.ADEQUACY_MIN_WALL_NS,
                core.ADEQUACY_MAX_CI_WIDTH) != (10000, 617, 100_000_000, 0.20):
            fail("frozen bootstrap/adequacy constants drifted")
        if (core.N_MIN, core.M_MAX, len(core.TARGET_CLASSES)) != (3, 60, 6):
            fail("frozen stratum constants drifted")
        if core.P609_WARM_CLASS != "AMD EPYC 9V74 80-Core Processor":
            fail("P609_WARM_CLASS drifted")
        if core.P609_REFERENCE != {
            "sefer_hpbmin1/sefer": (0.5121, 0.5069, 0.5173),
            "sefer_hpbmin1/mi": (1.4602, 1.4139, 1.5081),
            "sefer/mi": (2.8516, 2.7625, 2.9435),
        }:
            fail("P609_REFERENCE triple drifted")
        if (core.SCHEMA, core.SCHEMA_VERSION) != ("p617-global-allocator-record", 2):
            fail("v2 schema constants drifted")

    def pos_order_abba():
        for rep in range(1, REPS + 1):
            order = core.order_for(rep)
            if order != core.oa.p601_order_for(rep) or len(order) != 5 or set(order) != set(core.ARMS):
                fail(f"rep={rep}: bad ABBA order {order!r}")
        pos = {rep: {arm: i + 1 for i, arm in enumerate(core.order_for(rep))} for rep in range(1, REPS + 1)}
        for arm in core.ARMS:
            for p in range(1, 6):
                n = sum(1 for rep in range(1, REPS + 1) if pos[rep][arm] == p)
                if n != 16:
                    fail(f"arm {arm} position {p}: {n}/80 (expected 16/80)")
        for i in range(len(core.ARMS)):
            for j in range(i + 1, len(core.ARMS)):
                a, b = core.ARMS[i], core.ARMS[j]
                n_ab = sum(1 for rep in range(1, REPS + 1) if pos[rep][a] > pos[rep][b])
                if (n_ab, REPS - n_ab) != (40, 40):
                    fail(f"pair {a}/{b} order split {n_ab}/{REPS - n_ab}")
        after = before = imm_after = imm_before = nonadj = 0
        for rep in range(1, REPS + 1):
            pc, pb = pos[rep]["sefer_control"], pos[rep]["sefer"]
            after += pc > pb
            before += pc < pb
            if pc == pb + 1:
                imm_after += 1
            elif pb == pc + 1:
                imm_before += 1
            else:
                nonadj += 1
        if (after, before, imm_after, imm_before, nonadj) != (40, 40, 32, 32, 16):
            fail(f"anchor balance {(after, before, imm_after, imm_before, nonadj)}")

    def pos_normalization():
        samples = [
            ("  AMD   EPYC 9V74 80-Core Processor (4 logical cores)  ", "AMD EPYC 9V74 80-Core Processor"),
            ("AMD EPYC 7763 64-Core Processor (4 logical cores)", "AMD EPYC 7763 64-Core Processor"),
            ("Intel(R) Xeon(R) 6973P-C", "Intel(R) Xeon(R) 6973P-C"),
            ("  Intel(R)   Xeon(R) 6975P-C (8 logical cores) ", "Intel(R) Xeon(R) 6975P-C"),
        ]
        for raw, want in samples:
            got = core.normalize_class(raw)
            if got != want or got != core.oa.normalize_cpu(raw):
                fail(f"normalize_class({raw!r}) -> {got!r} (expected {want!r})")
        for bad in (None, "", "   ", "null", "NULL", "none", "(4 logical cores)"):
            _expect_fail(
                f"normalize_class accepted undefined/unparsed {bad!r}",
                lambda b=bad: core.normalize_class(b),
            )
        for class_key in (CLASS_9V74, CLASS_7763, "Intel(R) Xeon(R) 6973P-C", "Custom Synthetic CPU 42"):
            got = core.parse_machine_class(fixtures.machine_text(SCENARIO_W, class_key))
            if got != core.normalize_class(class_key):
                fail(f"parse_machine_class mismatch for {class_key!r}: {got!r}")
        _expect_fail("parse_machine_class accepted empty text", lambda: core.parse_machine_class(""))
        _expect_fail(
            "blank cpu_model mid-file accepted",
            lambda: core.parse_machine_class("cpu_model: \ncpu_vcpus: 4\n"),
        )
        _expect_fail(
            "blank cpu_model fell back to cpu",
            lambda: core.parse_machine_class(
                "cpu_model: \ncpu: AMD EPYC 9V74 80-Core Processor (4 logical cores)\n"
            ),
        )
        if core.parse_machine_class(
            "cpu: AMD EPYC 9V74 80-Core Processor (4 logical cores)\n"
        ) != CLASS_9V74:
            fail("cpu: only fallback parse wrong")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run_machine(str(_fixture_dir("pass") / "warm.machine.txt"))
        if buf.getvalue().strip() != f"p624 class: {CLASS_9V74}":
            fail(f"machine command output wrong: {buf.getvalue()!r}")
        with tempfile.TemporaryDirectory(prefix="p624_machine_") as td:
            _expect_fail("machine missing path accepted", lambda: run_machine(Path(td) / "missing.txt"))
            empty = Path(td) / "empty.txt"
            empty.write_text("", encoding="utf-8", newline="\n")
            _expect_fail("machine empty file accepted", lambda: run_machine(str(empty)))

    def pos_validation_roundtrip():
        for scenario in (SCENARIO_W, SCENARIO_R):
            core.validate_records(
                fixtures._synthetic_series(scenario, FIXTURE_REPS), scenario, "timing", FIXTURE_REPS
            )
            if core.parse_machine_class(fixtures.machine_text(scenario, CLASS_9V74)) != CLASS_9V74:
                fail(f"machine class parse failed for {scenario}")
        for case, (_w, _r, exp_wc, exp_rc) in fixtures.FIXTURE_CASES.items():
            base = _fixture_dir(case)
            for side, raw_name, mach_name, scenario, exp_class in (
                ("W", "warm.jsonl", "warm.machine.txt", SCENARIO_W, exp_wc),
                ("R", "repeat.jsonl", "repeat.machine.txt", SCENARIO_R, exp_rc),
            ):
                raw, mach = base / raw_name, base / mach_name
                if case == "invalid_class":
                    _expect_fail(
                        f"invalid_class {side} machine parsed",
                        lambda m=mach: core.parse_machine_class(m.read_text(encoding="utf-8")),
                    )
                else:
                    got = core.parse_machine_class(mach.read_text(encoding="utf-8"))
                    if got != exp_class:
                        fail(f"fixture {case} {side}: class {got!r} != {exp_class!r}")
                if _side_expected_validation(case, side):
                    _quiet(
                        core.validate_file, str(raw), scenario, "timing", FIXTURE_REPS,
                        machine_path=str(mach),
                    )
                else:
                    _expect_fail(
                        f"{case} {side} validation accepted",
                        lambda r=raw, s=scenario, m=mach: _quiet(
                            core.validate_file, str(r), s, "timing", FIXTURE_REPS,
                            machine_path=str(m),
                        ),
                    )

    def pos_split_boundaries():
        point, lo, hi, ok, _ = analysis.split_share_ci([(2 * core.TICK_NS * 5, 5) for _ in range(80)])
        if not ok or abs(point - 0.50) > 1e-12 or not lo >= 0.50:
            fail(f"X boundary unreachable: S={point} lo={lo} hi={hi}")
        point, lo, hi, ok, _ = analysis.split_share_ci([(2 * core.TICK_NS * 5 + 1, 5) for _ in range(80)])
        if not ok or not hi < 0.50:
            fail(f"Y boundary unreachable: S={point} lo={lo} hi={hi}")
        wt = 2 * core.TICK_NS * 5
        point, lo, hi, ok, _ = analysis.split_share_ci([(wt, 4)] * 40 + [(wt, 6)] * 40)
        if not ok or not (lo < 0.50 <= hi):
            fail(f"Z' coverage boundary unreachable: S={point} lo={lo} hi={hi}")
        for zero_pairs in ([(0, 5) for _ in range(10)], [(-5, 5) for _ in range(10)]):
            _, _, _, ok, why = analysis.split_share_ci(zero_pairs)
            if ok or not why:
                fail("nonpositive wall-residual sum must fail closed")
        _expect_fail(
            "non-tick kernel_ms accepted",
            lambda: analysis._stime_ticks({"kernel_ms": 5}, "selftest"),
        )

    def pos_ratio_and_control_boundaries():
        tcrit = core.tcrit_975(FIXTURE_REPS - 1)

        def by_ratio(ratio):
            by = {}
            for rep in range(1, FIXTURE_REPS + 1):
                by[(rep, "a")] = {"ns_per_op": 1000.0 * ratio}
                by[(rep, "b")] = {"ns_per_op": 1000.0}
            return by

        for boundary in (core.WIN_UPPER, core.GAP_UPPER):
            _, _, hi = core.ratio_ci(by_ratio(boundary), FIXTURE_REPS, "a", "b", tcrit)
            if not hi <= boundary:
                fail(f"ratio boundary {boundary} not reachable from below: {hi}")
            _, _, hi = core.ratio_ci(by_ratio(boundary + 1e-6), FIXTURE_REPS, "a", "b", tcrit)
            if not hi > boundary:
                fail(f"ratio boundary {boundary} not reachable from above: {hi}")

        def ctrl_ok(ratio):
            by = {}
            for rep in range(1, FIXTURE_REPS + 1):
                by[(rep, "sefer_control")] = {"ns_per_op": 1000.0 * ratio}
                by[(rep, "sefer")] = {"ns_per_op": 1000.0}
            return analysis.control_anchor(by, FIXTURE_REPS)[3]

        if not ctrl_ok(0.98) or not ctrl_ok(1.02):
            fail("control window endpoints must be inside [0.98, 1.02]")
        if ctrl_ok(0.979) or ctrl_ok(1.021):
            fail("control window must reject both outside edges")

    def pos_adequacy_boundaries():
        by_r = {(1, arm): {"wall_ns": core.ADEQUACY_MIN_WALL_NS} for arm in core.ARMS}
        fake = (0.5, 0.45, 0.55, True, "")
        wall_ok, width_ok, _, _, _ = analysis.adequacy_gate(by_r, 1, fake)
        if not wall_ok or not width_ok:
            fail("adequacy boundary exactly 100 ms / width 0.20 must pass")
        if analysis.adequacy_gate(by_r, 1, (0.5, 0.3999, 0.6002, True, ""))[1]:
            fail("adequacy width above 0.20 must fail")
        for key in by_r:
            by_r[key]["wall_ns"] = core.ADEQUACY_MIN_WALL_NS - 1
        if analysis.adequacy_gate(by_r, 1, fake)[0]:
            fail("adequacy boundary below 100 ms must fail")
        if analysis.adequacy_gate(by_r, 1, (None, None, None, False, "x"))[1]:
            fail("missing CI width must fail the width gate")

    def pos_fixture_reductions():
        expected_letter = {
            "pass": "X", "x_9v74": "X", "y_9v74": "Y", "zprime_9v74": "Z'",
            "zprime_coarse": "Z'", "zprime_transfer": "X", "control_fail": "Z'",
        }
        for case, letter in expected_letter.items():
            warm, repeat, wc, rc = _read_fixture_case(case)
            r_text = analysis.reduce_single(repeat, SCENARIO_R, FIXTURE_REPS, rc)
            point, lo, hi = _parse_split(r_text)
            if f"tentative letter (subject to Job W D and regime-SHAPE gates): {letter}" not in r_text:
                fail(f"fixture {case}: expected tentative letter {letter}")
            if case == "pass" and not point > 0.70:
                fail(f"pass split S point drifted: {point}")
            if case == "x_9v74" and not (0.50 < point < 0.60 and lo >= 0.50):
                fail(f"x_9v74 split S not near-X: {point} [{lo}; {hi}]")
            if case == "y_9v74" and not (point < 0.40 and hi < 0.50):
                fail(f"y_9v74 split S not Y: {point} [{lo}; {hi}]")
            if case == "zprime_9v74" and not (lo < 0.50 <= hi):
                fail(f"zprime_9v74 interval must cover 0.50: [{lo}; {hi}]")
            if case == "zprime_coarse" and not point > 1.0:
                fail(f"zprime_coarse split S should be large: {point}")
            adequacy_line = _line_starting(r_text, "- adequacy gate: min arm median wall")
            if case == "zprime_coarse":
                if "FAIL" not in adequacy_line:
                    fail("zprime_coarse adequacy gate must FAIL")
            elif "PASS" not in adequacy_line:
                fail(f"fixture {case}: adequacy gate must PASS")
            if "PASS" not in _line_starting(r_text, "- repeated-window residual reproduction"):
                fail(f"fixture {case}: residual reproduction must PASS")
            if "regime-SHAPE gate: deferred" not in r_text:
                fail(f"fixture {case}: single-job reducer must defer regime-SHAPE gate")
            if case == "control_fail":
                if "FAIL" not in _line_starting(r_text, "Control anchor sefer_control/sefer:"):
                    fail("control_fail: control anchor must FAIL")
            both = analysis.reduce_both(warm, repeat, FIXTURE_REPS, wc, rc)
            if "OUTCOME: INSUFFICIENT DATA" not in both:
                fail(f"fixture {case}: reduce_both must report INSUFFICIENT DATA")
            for token in ("OUTCOME: X", "OUTCOME: Y", "OUTCOME: Z'", "OUTCOME: D"):
                if token in both:
                    fail(f"fixture {case}: reduce_both must not issue {token!r}")
            shape_line = _line_starting(both, "- regime-SHAPE gate (Job R per-chain medians")
            if case == "zprime_transfer":
                if "FAIL" not in shape_line:
                    fail("zprime_transfer: regime-SHAPE gate must FAIL in reduce --both")
            elif "PASS" not in shape_line:
                fail(f"fixture {case}: regime-SHAPE gate must PASS")
        w9, r9, wc9, rc9 = _read_fixture_case("d_ii_9v74")
        w9_text = analysis.reduce_single(w9, SCENARIO_W, FIXTURE_REPS, wc9)
        if "Job W D: FIRES" not in w9_text:
            fail("d_ii_9v74: Job W D must fire")
        out9 = analysis.reduce_both(w9, r9, FIXTURE_REPS, wc9, rc9)
        if "- (ii) sefer_hpbmin1/mi upper <= 1.10: FIRES (same-class EPYC 9V74 reference;" not in out9:
            fail("d_ii_9v74: D(ii) same-class FIRES line missing")
        if "D(ii) descriptive-only" in out9:
            fail("d_ii_9v74: must not be descriptive-only")
        w_o, r_o, wc_o, rc_o = _read_fixture_case("d_ii_other")
        w_o_text = analysis.reduce_single(w_o, SCENARIO_W, FIXTURE_REPS, wc_o)
        if "Job W D: does not fire" not in w_o_text:
            fail("d_ii_other: Job W D must NOT fire on the other class")
        out_o = analysis.reduce_both(w_o, r_o, FIXTURE_REPS, wc_o, rc_o)
        if (
            "descriptive-only (not a trigger on class AMD EPYC 7763 64-Core Processor; "
            "active only in AMD EPYC 9V74 80-Core Processor); observed: yes (upper " not in out_o
        ):
            fail("d_ii_other: D(ii) descriptive-only observed line missing")
        if "D(ii) descriptive-only on class AMD EPYC 7763 64-Core Processor." not in out_o:
            fail("d_ii_other: descriptive-only P609 scope note missing")
        for label, out in (("d_ii_9v74", out9), ("d_ii_other", out_o)):
            if "OUTCOME: INSUFFICIENT DATA" not in out:
                fail(f"{label}: reduce_both must report INSUFFICIENT DATA")
            for token in ("OUTCOME: X", "OUTCOME: Y", "OUTCOME: Z'", "OUTCOME: D"):
                if token in out:
                    fail(f"{label}: output must not contain {token!r}")
        d9 = analysis.d_evaluation({(r["rep"], r["arm"]): r for r in w9}, FIXTURE_REPS, wc9)
        d_o = analysis.d_evaluation({(r["rep"], r["arm"]): r for r in w_o}, FIXTURE_REPS, wc_o)
        if d9["flags"] != (False, True, False, False) or not d9["d_ii_observed"]:
            fail(f"d_ii_9v74 flags wrong: {d9['flags']}")
        if d_o["flags"] != (False, False, False, False) or not d_o["d_ii_observed"]:
            fail(f"d_ii_other flags wrong: {d_o['flags']}")

    def pos_strata():
        r = FIXTURE_REPS
        w_clean = fixtures._synthetic_series(SCENARIO_W, r, pid_base=1000)
        r_pass = fixtures._synthetic_series(SCENARIO_R, r, kt_fn=fixtures.kt_const(16), pid_base=2000)
        r_y = fixtures._synthetic_series(SCENARIO_R, r, kt_fn=fixtures.kt_const(6), pid_base=3000)
        r_cover = fixtures._synthetic_series(SCENARIO_R, r, kt_fn=fixtures.kt_cover, pid_base=4000)
        w_dii = fixtures._synthetic_series(SCENARIO_W, r, ns_mult={"sefer_hpbmin1": 0.6}, pid_base=5000)
        w_anchor_fail = fixtures._synthetic_series(SCENARIO_W, r, control_fail=True, pid_base=6000)
        r_ctrl_fail = fixtures._synthetic_series(
            SCENARIO_R, r, kt_fn=fixtures.kt_const(16), control_fail=True, pid_base=7000
        )

        def eval_class(cls, tasks):
            return strata.evaluate_class(cls, tasks, r)

        row = eval_class(CLASS_9V74, [
            _task("W", w_clean, CLASS_9V74, "x_w"),
            _task("R", r_pass, CLASS_9V74, "x_r1"),
            _task("R", r_pass, CLASS_9V74, "x_r2"),
        ])
        if (row["letter"], row["status"], row["is_target"]) != ("X", "letter", True):
            fail(f"9V74 pass stratum expected X: {row['letter']}/{row['status']}")
        if (row["primary_w_id"], row["primary_r_id"]) != ("x_w", "x_r1"):
            fail("9V74 primary task ids wrong")
        if (row["w_valid"], row["r_valid"], row["valid_tasks"]) != (1, 2, 3):
            fail("9V74 task counts wrong")
        if row["d_flags"] != (False, False, False, False):
            fail(f"9V74 pass D flags wrong: {row['d_flags']}")
        if row["prereqs"] != (True, True, True, True, True) or row["s_state"] != "LOW":
            fail(f"9V74 pass prereqs/s_state wrong: {row['prereqs']}/{row['s_state']}")
        row_y = eval_class(CLASS_7763, [
            _task("W", w_clean, CLASS_7763, "y_w"),
            _task("R", r_y, CLASS_7763, "y_r1"),
            _task("R", r_y, CLASS_7763, "y_r2"),
        ])
        if (row_y["letter"], row_y["s_state"], row_y["d_ii_scope"]) != ("Y", "HIGH", "descriptive-only"):
            fail(f"7763 y stratum wrong: {row_y['letter']}/{row_y['s_state']}/{row_y['d_ii_scope']}")
        row_z = eval_class(CLASS_9V74, [
            _task("W", w_clean, CLASS_9V74, "z_w"),
            _task("R", r_cover, CLASS_9V74, "z_r1"),
            _task("R", r_cover, CLASS_9V74, "z_r2"),
        ])
        if (row_z["letter"], row_z["s_state"]) != ("Z'", "MID"):
            fail(f"zprime stratum expected Z'/MID: {row_z['letter']}/{row_z['s_state']}")
        row_d9 = eval_class(CLASS_9V74, [
            _task("W", w_dii, CLASS_9V74, "d9_w"),
            _task("R", r_pass, CLASS_9V74, "d9_r1"),
            _task("R", r_pass, CLASS_9V74, "d9_r2"),
        ])
        if row_d9["letter"] != "D" or row_d9["d_flags"] != (False, True, False, False):
            fail(f"d_ii_9v74 stratum wrong: {row_d9['letter']}/{row_d9['d_flags']}")
        if row_d9["d_ii_scope"] != "active" or not row_d9["d_ii_observed"]:
            fail("d_ii_9v74 stratum scope/observed wrong")
        row_do = eval_class(CLASS_7763, [
            _task("W", w_dii, CLASS_7763, "do_w"),
            _task("R", r_pass, CLASS_7763, "do_r1"),
            _task("R", r_pass, CLASS_7763, "do_r2"),
        ])
        if row_do["letter"] != "X" or row_do["d_flags"] != (False, False, False, False):
            fail(f"d_ii_other stratum expected X/no D: {row_do['letter']}/{row_do['d_flags']}")
        if row_do["d_flags"][1] is not False:
            fail("d_ii_other D(ii) flag must be false")
        if row_do["d_ii_scope"] != "descriptive-only" or not row_do["d_ii_observed"]:
            fail("d_ii_other stratum scope/observed wrong")
        row_ins = eval_class(CLASS_9V74, [
            _task("W", w_clean, CLASS_9V74, "i_w"),
            _task("R", r_pass, CLASS_9V74, "i_r"),
        ])
        if row_ins["status"] != "insufficient data" or row_ins["letter"] is not None:
            fail("2 valid tasks must stay insufficient data")
        if f"< n_min={core.N_MIN}" not in row_ins["detail"]:
            fail(f"insufficient detail missing n_min: {row_ins['detail']}")
        tasks_other = [
            _task("W", w_clean, CLASS_7763, "t_w"),
            _task("R", r_pass, CLASS_7763, "t_r1"),
            _task("R", r_pass, CLASS_7763, "t_r2"),
        ]
        res = strata.evaluate_tasks(tasks_other, r)
        if [x["class_key"] for x in res["rows"]] != list(core.TARGET_CLASSES):
            fail("evaluate_tasks must return all 6 target classes in order")
        if res["by_class"][CLASS_9V74]["status"] != "not observed":
            fail("absent target class must be not observed")
        if res["by_class"][CLASS_7763]["letter"] != "X":
            fail("present target class 7763 must be X")
        extra = "AMD EPYC 9999 Synthetic"
        tasks_extra = tasks_other + [
            _task("W", w_clean, extra, "e_w"),
            _task("R", r_pass, extra, "e_r1"),
            _task("R", r_pass, extra, "e_r2"),
        ]
        res_extra = strata.evaluate_tasks(tasks_extra, r)
        if [x["class_key"] for x in res_extra["rows"]] != list(core.TARGET_CLASSES) + [extra]:
            fail("evaluate_tasks must append extra observed classes after targets")
        if res_extra["by_class"][extra]["letter"] != "X" or res_extra["other_void_tasks"] != []:
            fail("extra observed class row / other_void_tasks wrong")
        row_unex = eval_class(CLASS_9V74, [
            _task("W", w_anchor_fail, CLASS_9V74, "u_w"),
            _task("R", r_pass, CLASS_9V74, "u_r1"),
            _task("R", r_pass, CLASS_9V74, "u_r2"),
        ])
        if row_unex["status"] != "insufficient data" or row_unex["letter"] is not None:
            fail("anchor-fail primary W with unexhausted repeats must be insufficient")
        if "fewer than two valid Job W repeats" not in row_unex["detail"]:
            fail(f"anchor-unexhausted detail wrong: {row_unex['detail']}")
        row_3w = eval_class(CLASS_9V74, [
            _task("W", w_anchor_fail, CLASS_9V74, "u_w1"),
            _task("W", w_anchor_fail, CLASS_9V74, "u_w2"),
            _task("W", w_anchor_fail, CLASS_9V74, "u_w3"),
            _task("R", r_pass, CLASS_9V74, "u_r3"),
        ])
        if row_3w["letter"] != "D" or row_3w["d_flags"][3] is not True:
            fail(f"3 valid W with failing anchor expected D(iv), got {row_3w['letter']}")
        row_p1 = eval_class(CLASS_9V74, [
            _task("W", w_clean, CLASS_9V74, "p1_w1"),
            _task("W", w_dii, CLASS_9V74, "p1_w2"),
            _task("R", r_pass, CLASS_9V74, "p1_r"),
        ])
        if row_p1["letter"] != "X" or row_p1["primary_w_id"] != "p1_w1" or row_p1["d_flags"] != (False, False, False, False):
            fail(f"primary W clean must stay X: {row_p1['letter']}/{row_p1['d_flags']}")
        row_p2 = eval_class(CLASS_9V74, [
            _task("W", w_dii, CLASS_9V74, "p2_w1"),
            _task("W", w_clean, CLASS_9V74, "p2_w2"),
            _task("R", r_pass, CLASS_9V74, "p2_r"),
        ])
        if row_p2["letter"] != "D" or row_p2["primary_w_id"] != "p2_w1":
            fail(f"primary W D-trigger must stay D: {row_p2['letter']}")
        row_p3 = eval_class(CLASS_9V74, [
            _task("W", w_clean, CLASS_9V74, "p3_w"),
            _task("R", r_ctrl_fail, CLASS_9V74, "p3_r1"),
            _task("R", r_pass, CLASS_9V74, "p3_r2"),
        ])
        if (row_p3["letter"], row_p3["primary_r_id"], row_p3["prereqs"][0]) != ("Z'", "p3_r1", False):
            fail(f"primary R anchor-fail must yield Z': {row_p3['letter']}/{row_p3['primary_r_id']}/{row_p3['prereqs']}")
        tasks_void = [
            _task("W", w_clean, CLASS_9V74, "v_w"),
            _task("R", r_pass, CLASS_9V74, "v_r1"),
            _task("R", r_pass, CLASS_9V74, "v_r2"),
            _task("R", None, CLASS_9V74, "v_void", status="VOID"),
            _task("R", None, None, "none-task", status="VOID"),
        ]
        res_void = strata.evaluate_tasks(tasks_void, r)
        row_v = res_void["by_class"][CLASS_9V74]
        if (row_v["seen_tasks"], row_v["valid_tasks"], row_v["void_tasks"], row_v["letter"]) != (4, 3, 1, "X"):
            fail(
                "VOID task should count seen/void only: "
                f"{row_v['seen_tasks']}/{row_v['valid_tasks']}/{row_v['void_tasks']} letter={row_v['letter']}"
            )
        if res_void["other_void_tasks"] != ["none-task"]:
            fail(f"class-None task missing from other_void_tasks: {res_void['other_void_tasks']}")

        perm_tasks = [
            _task("R", r_cover, CLASS_9V74, "perm_r2", run_id=101),
            _task("W", w_dii, CLASS_9V74, "perm_w2", run_id=101),
            _task("R", r_pass, CLASS_9V74, "perm_r1", run_id=100),
            _task("W", w_clean, CLASS_9V74, "perm_w1", run_id=100),
        ]
        row_perm = eval_class(CLASS_9V74, perm_tasks)
        if row_perm["letter"] != "X" or (row_perm["primary_w_id"], row_perm["primary_r_id"]) != ("perm_w1", "perm_r1"):
            fail(f"chronological primary must ignore input order: {row_perm['letter']}/{row_perm['primary_w_id']}/{row_perm['primary_r_id']}")
        ordered_ids = [(t["run_id"], t["job"], t["task_id"]) for t in strata.order_tasks(perm_tasks)]
        if ordered_ids != [
            (100, "warm", "perm_w1"), (100, "repeat", "perm_r1"),
            (101, "warm", "perm_w2"), (101, "repeat", "perm_r2"),
        ]:
            fail(f"order_tasks chronological order wrong: {ordered_ids}")
        num_tasks = [
            _task("W", w_clean, CLASS_9V74, "late10_w", run_id=10),
            _task("R", r_pass, CLASS_9V74, "late10_r", run_id=10),
            _task("W", w_dii, CLASS_9V74, "early9_w", run_id=9),
            _task("R", r_pass, CLASS_9V74, "early9_r", run_id=9),
        ]
        row_num = eval_class(CLASS_9V74, num_tasks)
        if row_num["letter"] != "D" or (row_num["primary_w_id"], row_num["primary_r_id"]) != ("early9_w", "early9_r"):
            fail(f"later-input earlier numeric run_id must be primary: {row_num['letter']}/{row_num['primary_w_id']}/{row_num['primary_r_id']}")
        attempt_tasks = [
            _task("W", w_clean, CLASS_9V74, "att_w", run_id=50, run_attempt=2, job="warm"),
            _task("R", r_pass, CLASS_9V74, "att_r", run_id=50, run_attempt=1, job="repeat"),
        ]
        if [t["task_id"] for t in strata.order_tasks(attempt_tasks)] != ["att_r", "att_w"]:
            fail("order_tasks must sort run_attempt before job rank")

        def _must_fail_order(tasks, label):
            try:
                strata.order_tasks(tasks)
            except Exception:
                return
            fail(f"order_tasks must fail closed: {label}")

        dup_tasks = [
            _task("W", w_clean, CLASS_9V74, "dup_w1", run_id=77),
            _task("W", w_dii, CLASS_9V74, "dup_w2", run_id=77, run_attempt=2),
        ]
        _must_fail_order(dup_tasks, "duplicate (run_id, job)")
        missing_run = dict(_task("W", w_clean, CLASS_9V74, "miss_run", run_id=88))
        del missing_run["run_id"]
        _must_fail_order([missing_run], "missing run_id")
        _must_fail_order([_task("W", w_clean, CLASS_9V74, "bad_id", run_id=0)], "invalid run_id")
        _must_fail_order([_task("W", w_clean, CLASS_9V74, "bad_att", run_id=89, run_attempt=0)], "invalid run_attempt")
        _must_fail_order([_task("W", w_clean, CLASS_9V74, "bad_job", run_id=90, job="repeat")], "side/job mismatch")
        _must_fail_order([_task("W", w_clean, CLASS_9V74, "bad_job2", run_id=91, job="other")], "invalid job")
        try:
            eval_class(CLASS_9V74, dup_tasks)
        except Exception:
            pass
        else:
            fail("evaluate_class must fail closed on duplicate (run_id, job)")

    def pos_fixture_drift():
        committed = _HERE / "fixtures" / "cases"
        if not committed.is_dir():
            fail(f"missing committed fixtures dir: {committed}")
        names = {"warm.jsonl", "repeat.jsonl", "warm.machine.txt", "repeat.machine.txt"}
        committed_cases = {p.name for p in committed.iterdir() if p.is_dir()}
        if committed_cases != set(fixtures.FIXTURE_CASES):
            fail(f"committed fixture cases differ: {sorted(committed_cases ^ set(fixtures.FIXTURE_CASES))}")
        with tempfile.TemporaryDirectory(prefix="p624_fixture_drift_") as td:
            _quiet(fixtures.gen_fixtures, td)
            for case in fixtures.FIXTURE_CASES:
                cdir = committed / case
                files = {p.name for p in cdir.iterdir()}
                if files != names:
                    fail(f"fixture {case}: unexpected files {sorted(files)}")
                for name in sorted(names):
                    a = (cdir / name).read_bytes()
                    b = (Path(td) / case / name).read_bytes()
                    if a != b:
                        fail(f"fixture drift: {case}/{name} ({len(a)} vs {len(b)} bytes)")
                    if b"\r" in a:
                        fail(f"fixture CR byte: {case}/{name}")
        readme = _HERE / "fixtures" / "README.md"
        if not readme.is_file() or b"\r" in readme.read_bytes():
            fail("fixtures/README.md missing or contains CR bytes")

    def pos_identity():
        machine_ok = fixtures.machine_text(SCENARIO_W, CLASS_9V74)
        digests = ("d" * 64, "a" * 64, "b" * 64, "c" * 64)
        names = ("sefer", "sefer_rmmin1", "sefer_hpbmin1", "mimalloc")
        path_form = "".join(f"{digests[i]}  target/p624_warm/bin/{name}\n" for i, name in enumerate(names))
        bare = "".join(f"{digests[i]}  {name}\n" for i, name in enumerate(names))

        def run(bin_text, machine_text=machine_ok, scenario=SCENARIO_W, abs_prefix=False):
            with tempfile.TemporaryDirectory(prefix="p624_identity_") as td:
                d = Path(td)
                if abs_prefix:
                    prefix = str(d).replace("\\", "/")
                    bin_text = "".join(
                        f"{digests[i]}  {prefix}/p624_out/bin/{name}\n" for i, name in enumerate(names)
                    )
                (d / "bin.sha256").write_text(bin_text, encoding="utf-8", newline="\n")
                (d / "machine.txt").write_text(machine_text, encoding="utf-8", newline="\n")
                try:
                    return True, core.identity(str(d), scenario, quiet=True)
                except Fail as exc:
                    return False, str(exc)

        ok, data = run(path_form)
        if not ok or data["class"] != CLASS_9V74:
            fail(f"identity rejected path form or class: {data}")
        if not run(bare)[0]:
            fail("identity rejected bare bin names")
        missing = "".join(line for line in path_form.splitlines(True) if "hpbmin1" not in line)
        if run(missing)[0]:
            fail("identity accepted missing binary")
        if run(path_form + f"{'e' * 64}  bin/extra\n")[0]:
            fail("identity accepted extra binary")
        if run(path_form + f"{'e' * 64}  bin/sefer\n")[0]:
            fail("identity accepted duplicate binary name")
        if run(path_form.replace("d" * 64, "z" * 64, 1))[0]:
            fail("identity accepted non-hex digest")
        if run(path_form.replace("a" * 64, "d" * 64, 1))[0]:
            fail("identity accepted shared digest")
        no_cpu_flags = "\n".join(l for l in machine_ok.splitlines() if not l.startswith("cpu_flags:")) + "\n"
        if run(bare, no_cpu_flags)[0]:
            fail("identity accepted machine missing cpu_flags")
        no_lock = "\n".join(
            l for l in machine_ok.splitlines() if not l.startswith("Cargo.lock SHA-256:")
        ) + "\n"
        if run(bare, no_lock)[0]:
            fail("identity accepted machine missing Cargo.lock SHA-256")
        if run(bare, fixtures.machine_text(SCENARIO_W, None))[0]:
            fail("identity accepted machine with unparsed class")
        if run(bare, fixtures.machine_text(SCENARIO_R, CLASS_9V74))[0]:
            fail("identity accepted machine scenario mismatch")
        for class_key in (CLASS_7763, "AMD EPYC 9999 Synthetic Processor"):
            ok, data = run(bare, fixtures.machine_text(SCENARIO_W, class_key))
            if not ok or data["class"] != class_key:
                fail(f"identity rejected other CPU class {class_key!r}: {data}")
        ansi_ok = machine_ok + "\x1b[2m└──\x1b[0m mimalloc v0.1.52\n" + "\x1b[2m \x1b[0m   \x1b[96m\x1b[1m[dev-dependencies]\x1b[39m\x1b[22m\n"
        ok, data = run(None, ansi_ok, abs_prefix=True)
        if not ok or data["class"] != CLASS_9V74:
            fail(f"identity rejected ANSI machine text or absolute bin paths: {data}")

    def _write_collect_fixture(out, scenario, reps, class_key=CLASS_9V74):
        (out / "host.txt").write_text("synthetic-host\n", encoding="utf-8", newline="\n")
        (out / "machine.txt").write_text(
            fixtures.machine_text(scenario, class_key), encoding="utf-8", newline="\n"
        )
        records = fixtures._synthetic_series(
            scenario, reps, kt_fn=fixtures.kt_const(16),
            pid_base=30000 if scenario == SCENARIO_R else 10000,
        )
        by = {(r["rep"], r["arm"]): r for r in records}
        order = []
        for rep in range(1, reps + 1):
            for pos, label in enumerate(core.order_for(rep), 1):
                order.append(f"timing\t{rep}\t{pos}\t{label}\n")
                rec = dict(by[(rep, label)])
                rec.pop("rep")
                base = out / f"timing_{scenario}_{label}_rep{rep}"
                with open(str(base) + ".stdout", "w", encoding="utf-8", newline="\n") as fh:
                    if scenario == SCENARIO_R:
                        fh.write("RESULT stub=true\n")
                    fh.write(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")
                (out / f"timing_{scenario}_{label}_rep{rep}.status").write_text(
                    "0\n", encoding="utf-8", newline="\n"
                )
        (out / "order.txt").write_text("".join(order), encoding="utf-8", newline="\n")

    def pos_collect_roundtrip():
        reps = 3
        with tempfile.TemporaryDirectory(prefix="p624_collect_") as td:
            root = Path(td)
            dirs = {}
            for scenario in (SCENARIO_W, SCENARIO_R):
                out = root / ("out_" + scenario)
                out.mkdir()
                _write_collect_fixture(out, scenario, reps)
                _quiet(core.collect, scenario, str(out), reps)
                _quiet(
                    core.validate_file, str(out / "raw.jsonl"), scenario, "timing", reps,
                    machine_path=str(out / "machine.txt"),
                )
                _quiet(run_validate, str(out / "raw.jsonl"), scenario, "timing", reps)
                if len(core.load_raw(str(out / "raw.jsonl"))) != reps * len(core.ARMS):
                    fail(f"collect {scenario}: wrong raw row count")
                dirs[scenario] = out
            out = dirs[SCENARIO_W]
            scenario = SCENARIO_W
            stdout_path = out / f"timing_{scenario}_sefer_rep1.stdout"
            good_stdout = stdout_path.read_text(encoding="utf-8")
            good_order = (out / "order.txt").read_text(encoding="utf-8")
            good_machine = (out / "machine.txt").read_text(encoding="utf-8")

            def expect_collect_fail(label):
                _expect_fail(label, lambda: _quiet(core.collect, scenario, str(out), reps))

            stdout_path.write_text("result broken=1\n" + good_stdout, encoding="utf-8", newline="\n")
            expect_collect_fail("collect accepted malformed RESULT preamble")
            stdout_path.write_text(good_stdout, encoding="utf-8", newline="\n")
            stdout_path.write_text(good_stdout + '{"second":true}\n', encoding="utf-8", newline="\n")
            expect_collect_fail("collect accepted two JSON lines")
            stdout_path.write_text(good_stdout, encoding="utf-8", newline="\n")
            lines = good_order.splitlines()
            lines[0] = "timing\t1\t7\tsefer"
            (out / "order.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            expect_collect_fail("collect accepted corrupted order line (wrong position)")
            lines[0] = "timing\t1\t1\tmi"
            (out / "order.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            expect_collect_fail("collect accepted corrupted order line (wrong label)")
            (out / "order.txt").write_text(good_order, encoding="utf-8", newline="\n")
            (out / "machine.txt").write_text(
                fixtures.machine_text(scenario, None), encoding="utf-8", newline="\n"
            )
            expect_collect_fail("collect accepted missing O5r class")
            (out / "machine.txt").write_text(good_machine, encoding="utf-8", newline="\n")

    def pos_slot_contract():
        check_slot_yml_contract()
        real = _HERE.parents[2] / ".github" / "workflows" / "p624_slot.yml"
        text = real.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="p624_contract_") as td:
            bad = Path(td) / "p624_slot.yml"
            bad.write_text(
                text.replace("jobs:\n", "  pull_request:\n\njobs:\n", 1),
                encoding="utf-8", newline="\n",
            )
            _expect_fail(
                "slot contract accepted pull_request trigger",
                lambda: check_slot_yml_contract(str(bad)),
            )
            bad.write_text(
                text.replace("jobs:\n", "  # note: (rep + si + k) % 5\n\njobs:\n", 1),
                encoding="utf-8", newline="\n",
            )
            _expect_fail(
                "slot contract accepted P617 rotation formula",
                lambda: check_slot_yml_contract(str(bad)),
            )
            bad.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
            _expect_fail(
                "slot contract accepted CR bytes",
                lambda: check_slot_yml_contract(str(bad)),
            )
            out_write = text.replace('} > "$RUNNER_TEMP/p624_machine_$SCENARIO.txt"', '} > "$OUT/machine.txt"', 1)
            if out_write == text:
                fail("slot contract mutation did not change workflow text (first-step $OUT write)")
            bad.write_text(out_write, encoding="utf-8", newline="\n")
            _expect_fail(
                "slot contract accepted first step writing to $OUT",
                lambda: check_slot_yml_contract(str(bad)),
            )
            no_pipefail = text.replace("set -euo pipefail", "set -eu", 1)
            if no_pipefail == text:
                fail("slot contract mutation did not change workflow text (missing pipefail)")
            bad.write_text(no_pipefail, encoding="utf-8", newline="\n")
            _expect_fail(
                "slot contract accepted pipe without pipefail",
                lambda: check_slot_yml_contract(str(bad)),
            )
            no_color = text.replace("cargo tree -i libmimalloc-sys --color never", "cargo tree -i libmimalloc-sys", 1)
            if no_color == text:
                fail("slot contract mutation did not change workflow text (missing --color never)")
            bad.write_text(no_color, encoding="utf-8", newline="\n")
            _expect_fail(
                "slot contract accepted cargo tree without --color never",
                lambda: check_slot_yml_contract(str(bad)),
            )

    def pos_module_line_counts():
        for path in sorted(_HERE.glob("*.py")):
            data = path.read_bytes()
            if b"\r" in data:
                fail(f"{path.name}: CR byte")
            count = len(data.decode("utf-8").splitlines())
            if count > 1000:
                fail(f"{path.name}: {count} lines (> 1000)")

    check("frozen constants and derived counts", pos_constants)
    check("ABBA order balance and anchor adjacency", pos_order_abba)
    check("O5r class normalization and machine parsing", pos_normalization)
    check("validation roundtrip and committed fixture expectations", pos_validation_roundtrip)
    check("split S boundaries both sides (X/Y/Z')", pos_split_boundaries)
    check("ratio and control window boundaries both sides", pos_ratio_and_control_boundaries)
    check("adequacy boundaries both sides", pos_adequacy_boundaries)
    check("fixture reducer outputs and D(ii) class scope", pos_fixture_reductions)
    check("class strata letters, scope, primaries and task counting", pos_strata)
    check("committed fixtures byte-equality drift guard", pos_fixture_drift)
    check("identity oracle forms and negatives", pos_identity)
    check("collect fail-closed roundtrip and negatives", pos_collect_roundtrip)
    check("workflow yml contract", pos_slot_contract)
    check("module line counts under 1000 and LF", pos_module_line_counts)
    if failures:
        for item in failures:
            print(f"FAIL: {item}")
        raise SystemExit(1)
    print(f"p624 selftest ok: {len(passed)} checks passed")
    for name in passed:
        print(f"  ok: {name}")


# --------------------------------------------------------------------- CLI
def _usage():
    print(
        "usage: p624_slot_tools.py --selftest | --emul | "
        "machine MACHINE_TXT | validate RAW.jsonl SCENARIO KIND REPS [MACHINE_TXT] | "
        "reduce RAW.jsonl SCENARIO KIND REPS [MACHINE_TXT] | "
        "reduce --both WARM_RAW.jsonl REPEAT_RAW.jsonl REPS [WARM_MACHINE] [REPEAT_MACHINE] | "
        "collect SCENARIO OUTDIR [REPS] | identity DIR SCENARIO | gen-fixtures OUTDIR",
        file=sys.stderr,
    )
    raise SystemExit(2)


def main(argv):
    if not argv or argv[0] == "--selftest":
        selftest()
        return 0
    cmd = argv[0]
    try:
        if cmd == "--emul":
            if str(_HERE) not in sys.path:
                sys.path.insert(0, str(_HERE))
            import p624_slot_shell_emul  # noqa: E402
            return p624_slot_shell_emul.emul()
        if cmd == "machine":
            if len(argv) != 2:
                _usage()
            run_machine(argv[1])
            return 0
        if cmd == "validate":
            if len(argv) not in (5, 6):
                _usage()
            raw, scenario, kind, reps_s = argv[1:5]
            run_validate(raw, scenario, kind, int(reps_s), argv[5] if len(argv) == 6 else None)
            return 0
        if cmd == "reduce":
            if len(argv) >= 2 and argv[1] == "--both":
                if len(argv) not in (5, 6, 7):
                    _usage()
                warm_raw, repeat_raw, reps_s = argv[2:5]
                run_reduce_both(
                    warm_raw, repeat_raw, int(reps_s),
                    argv[5] if len(argv) >= 6 else None,
                    argv[6] if len(argv) == 7 else None,
                )
                return 0
            if len(argv) not in (5, 6):
                _usage()
            raw, scenario, kind, reps_s = argv[1:5]
            run_reduce(raw, scenario, kind, int(reps_s), argv[5] if len(argv) == 6 else None)
            return 0
        if cmd == "collect":
            if len(argv) not in (3, 4):
                _usage()
            scenario, out_dir = argv[1], argv[2]
            core.collect(scenario, out_dir, int(argv[3]) if len(argv) == 4 else REPS)
            return 0
        if cmd == "identity":
            if len(argv) != 3:
                _usage()
            core.identity(argv[1], argv[2])
            return 0
        if cmd == "gen-fixtures":
            if len(argv) != 2:
                _usage()
            fixtures.gen_fixtures(argv[1])
            return 0
    except Fail as exc:
        print(f"p624 {cmd}: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"p624 {cmd}: {exc}", file=sys.stderr)
        return 1
    _usage()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
