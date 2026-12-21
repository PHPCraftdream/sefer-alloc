#!/usr/bin/env python3
"""P624 class stratification and coverage plan check (task #546, Revision 2).

Deterministic, stdlib-only, read-only recomputation (no file writes, no
network) from the committed P609/P615/P617 archives of the P624 Revision 2
class-stratification plan:

  - normalized CPU class table over the same 21 archived tasks as
    p624_order_audit.py (Revision 2 rule: trim, strip trailing
    " (<N> logical cores)", collapse whitespace, case-sensitive), cross-checked
    against p624_order_audit.build_audit()
  - class coverage model: n_min = 3 valid tasks per class (SS8(a): 1 primary
    dispatch + 2 repeats), 1 dispatch = 2 independent task draws (Job W, Job
    R), conditional i.i.d. multinomial per task with empirical p_c = k/21,
    M = 60 dispatches (120 task draws)
  - expected dispatches to cover all 6 target classes (value iteration over
    the capped count-state DP, 4^6 = 4096 states) and P(all 6 targets covered
    by M = 60) (exact-state forward DP)
  - P617 duration/cost recomputation: frozen external durations from read-only
    gh run view (run ids cross-checked against manifest.sha256.json) plus
    measured wall from the committed raw.jsonl (80 reps x 5 arm medians)

Run with: python -B -I -X utf8 docs/perf/p624/p624_class_plan_check.py --check
--check prints the canonical lines and exits 0 on success; any assertion
failure exits non-zero. --selftest runs the same assertions and appends a
"selftest OK: ..." line. Default mode prints the same canonical lines.
"""

import argparse
import importlib.util
import json
import math
import re
import statistics
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER_AUDIT_PATH = HERE / "p624_order_audit.py"

# SS8(a): 1 primary dispatch + 2 repeats = 3 valid tasks per class.
SS8A_PRIMARY = 1
SS8A_REPEATS = 2
N_MIN = SS8A_PRIMARY + SS8A_REPEATS

# One dispatch = Job W task + Job R task; each job archive carries its own
# machine.txt CPU class, so the two task draws are independent.
TASKS_PER_DISPATCH = 2

M_MAX = 60
REPS_80 = 80
R_BASE_REPEAT = 512
R_CHOSEN = 1024

P617_ARMS = ("sefer", "sefer_control", "sefer_rmmin1", "sefer_hpbmin1", "mi")

TARGET_CLASSES = (
    "INTEL(R) XEON(R) PLATINUM 8573C",
    "AMD EPYC 7763 64-Core Processor",
    "AMD EPYC 9V74 80-Core Processor",
    "Intel(R) Xeon(R) 6973P-C",
    "Intel(R) Xeon(R) 6975P-C",
    "AMD EPYC 9V45 96-Core Processor",
)

P617_RUN_IDS = {
    "run2": 50691168885,
    "rep1": 50691815439,
    "rep2": 50692457976,
}

# Frozen external duration constants, provenance: read-only
#   gh run view <run id> --repo PHPCraftdream/sefer-alloc --json createdAt,updatedAt,jobs
# run-level = updatedAt - createdAt; job-level = completedAt - startedAt
# (whole seconds). Run ids are cross-checked against manifest.sha256.json.
P617_DURATION_SECONDS = {
    "run2": {"run": 217, "warm": 68, "repeat": 165},
    "rep1": {"run": 177, "warm": 66, "repeat": 168},
    "rep2": {"run": 178, "warm": 74, "repeat": 168},
}

EXPECTED_REPEAT_WALL = {"run2": 95.635, "rep1": 92.929, "rep2": 103.112}
EXPECTED_DISPATCH_WALL = {"run2": 260.635, "rep1": 260.929, "rep2": 271.112}
EXPECTED_MEAN_DISPATCH = 264.225

STATE_BASE = N_MIN + 1
STATE_COUNT = STATE_BASE ** len(TARGET_CLASSES)


def load_order_audit():
    spec = importlib.util.spec_from_file_location("p624_order_audit", str(ORDER_AUDIT_PATH))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize_cpu(text):
    cleaned = text.strip()
    cleaned = re.sub(r"\s*\(\d+\s+logical cores\)\s*$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    assert cleaned, "empty CPU model after normalization"
    return cleaned


def recompute_class_counts(oa):
    """Re-parse the same 21 archived tasks and cross-check normalization."""
    counts = {}

    def bump_cpu(model_text):
        model = normalize_cpu(model_text)
        assert model == oa.normalize_cpu(model_text), (
            "normalization rule disagrees with p624_order_audit for %r" % (model_text,)
        )
        counts[model] = counts.get(model, 0) + 1

    p609_machine_files = sorted(oa.P609_RESULTS.glob("machine-*.txt"))
    assert len(p609_machine_files) == 3
    for path in p609_machine_files:
        match = re.search(r"^cpu:\s*(.+?)\s*$", path.read_text(encoding="utf-8"), re.M)
        assert match is not None, "missing cpu line in %s" % path.name
        bump_cpu(match.group(1))
    p615_count = 0
    for run in oa.P615_RUNS:
        for scenario in oa.P615_SCENARIOS:
            data = oa.load_p615(run, scenario)
            match = re.search(r"(?:^|;\s*)cpu=([^;]+)", data["host"], re.M)
            assert match is not None, "missing cpu field in P615 host.txt"
            bump_cpu(match.group(1))
            p615_count += 1
    p617_count = 0
    for run in oa.P617_RUNS:
        for job in oa.P617_JOBS:
            data = oa.load_p617(run, job)
            match = re.search(r"^cpu:\s*(.+?)\s*$", data["machine"], re.M)
            assert match is not None, "missing cpu line in P617 machine.txt"
            bump_cpu(match.group(1))
            p617_count += 1
    assert len(p609_machine_files) == 3 and p615_count == 12 and p617_count == 6
    return counts


def encode_state(counts):
    assert len(counts) == len(TARGET_CLASSES)
    value = 0
    for count in counts:
        assert 0 <= count <= N_MIN, "state count out of range: %r" % (count,)
        value = value * STATE_BASE + count
    return value


def decode_state(index):
    counts = []
    for _ in TARGET_CLASSES:
        counts.append(index % STATE_BASE)
        index //= STATE_BASE
    counts.reverse()
    return tuple(counts)


def transition_table(probs):
    """Capped count-state transitions for 1 dispatch = 2 independent task draws.

    States are count vectors in {0..N_MIN}^6 encoded base (N_MIN+1); counts are
    capped at N_MIN. The two draws of a dispatch are independent and may hit
    the same class.
    """
    assert len(probs) == len(TARGET_CLASSES)
    assert abs(sum(probs) - 1.0) < 1e-12
    pair_probs = [
        (a, b, probs[a] * probs[b])
        for a in range(len(TARGET_CLASSES))
        for b in range(len(TARGET_CLASSES))
    ]
    table = []
    for state in range(STATE_COUNT):
        counts = list(decode_state(state))
        acc = {}
        for a, b, prob in pair_probs:
            nxt = counts[:]
            if nxt[a] < N_MIN:
                nxt[a] += 1
            if nxt[b] < N_MIN:
                nxt[b] += 1
            target = encode_state(nxt)
            acc[target] = acc.get(target, 0.0) + prob
        row = tuple(sorted(acc.items()))
        assert abs(sum(prob for _, prob in row) - 1.0) < 1e-12
        assert all(-1e-15 <= prob <= 1.0 + 1e-12 for _, prob in row)
        table.append(row)
    assert len(table) == STATE_COUNT == 4 ** 6 == 4096
    return table


def expected_dispatches_to_cover(table, target_state):
    """Value iteration: E(s)=0 at target, E(s)=1+sum P(s->s') E(s'); tol 1e-13."""
    values = [0.0] * STATE_COUNT
    iterations = 0
    while True:
        new = [0.0] * STATE_COUNT
        max_diff = 0.0
        for state in range(STATE_COUNT):
            if state == target_state:
                continue
            value = 1.0
            for nxt, prob in table[state]:
                if nxt != target_state:
                    value += prob * values[nxt]
            diff = abs(value - values[state])
            if diff > max_diff:
                max_diff = diff
            new[state] = value
        values = new
        iterations += 1
        assert iterations < 10000, "value iteration did not converge"
        if max_diff < 1e-13:
            break
    assert values[target_state] == 0.0
    return values[encode_state((0,) * len(TARGET_CLASSES))], iterations


def coverage_probability_by(table, dispatches, target_state):
    """Forward exact-state DP for exactly `dispatches` dispatches."""
    dist = [0.0] * STATE_COUNT
    dist[encode_state((0,) * len(TARGET_CLASSES))] = 1.0
    for _ in range(dispatches):
        new = [0.0] * STATE_COUNT
        for state in range(STATE_COUNT):
            state_prob = dist[state]
            if state_prob == 0.0:
                continue
            for nxt, prob in table[state]:
                new[nxt] += state_prob * prob
        dist = new
    assert abs(sum(dist) - 1.0) < 1e-9
    return dist[target_state]


def verify_manifest_run_ids(p617_results):
    manifest = json.loads((p617_results / "manifest.sha256.json").read_text(encoding="utf-8"))
    archives = manifest["archives"]
    for run in ("run2", "rep1", "rep2"):
        for job in ("warm", "repeat"):
            name = "p617-%s-%s.tar.gz" % (run, job)
            assert name in archives, "missing archive entry %s" % name
            assert int(archives[name]["run_id"]) == P617_RUN_IDS[run], (
                "run id mismatch for %s: %r != %r"
                % (name, archives[name]["run_id"], P617_RUN_IDS[run])
            )


def measured_walls_from_archives(oa):
    """Measured wall seconds per run/job: 80 reps x 5 arm medians (raw.jsonl)."""
    walls = {}
    for run in oa.P617_RUNS:
        walls[run] = {}
        for job in oa.P617_JOBS:
            data = oa.load_p617(run, job)
            rows = data["rows"]
            by = data["by"]
            assert len(rows) == 400 and len(by) == 400, (
                "expected 400 raw.jsonl records for %s/%s" % (run, job)
            )
            assert {row["arm"] for row in rows} == set(P617_ARMS)
            arm_medians = {}
            for arm in P617_ARMS:
                assert sum(1 for row in rows if row["arm"] == arm) == 80, (
                    "expected 80 records for arm %s in %s/%s" % (arm, run, job)
                )
                vals = [float(by[(rep, arm)]["wall_ns"]) for rep in range(1, REPS_80 + 1)]
                assert len(vals) == 80
                arm_medians[arm] = statistics.median(vals)
            assert len(arm_medians) == 5
            walls[run][job] = REPS_80 * sum(arm_medians.values()) / 1e9
    return walls


def build_plan():
    oa = load_order_audit()
    assert tuple(P617_ARMS) == tuple(oa.P617_ARMS)
    assert tuple(oa.P617_RUNS) == ("run2", "rep1", "rep2")
    audit = oa.build_audit()
    cpu_counts = audit["cpu_counts"]
    cpu_total = audit["cpu_total"]
    assert cpu_total == 21
    assert len(cpu_counts) == 6
    assert set(TARGET_CLASSES) == set(cpu_counts.keys())

    # Cross-check the Revision 2 normalization rule on the same 21 archived tasks.
    local_counts = recompute_class_counts(oa)
    assert local_counts == cpu_counts, "normalization cross-check disagrees with order_audit"
    assert sum(local_counts.values()) == cpu_total == 21
    assert len(local_counts) == len(TARGET_CLASSES) == 6
    casefold_classes = {name.casefold() for name in cpu_counts}
    casefold_collisions = len(cpu_counts) - len(casefold_classes)
    assert casefold_collisions == 0

    assert N_MIN == 3 == SS8A_PRIMARY + SS8A_REPEATS
    assert TASKS_PER_DISPATCH == 2
    assert M_MAX == 60

    n_draws = TASKS_PER_DISPATCH * M_MAX
    assert n_draws == 120
    targets = sorted(TARGET_CLASSES, key=lambda name: (-cpu_counts[name], name))

    class_rows = []
    for name in targets:
        k = cpu_counts[name]
        p = Fraction(k, cpu_total)
        q = 1 - p
        expected_tasks = Fraction(n_draws * k, cpu_total)
        shortfall = sum(
            math.comb(n_draws, j) * (p ** j) * (q ** (n_draws - j))
            for j in range(N_MIN)
        )
        assert 0 <= shortfall <= 1
        class_rows.append({
            "name": name,
            "k": k,
            "p": p,
            "expected_tasks": expected_tasks,
            "shortfall": shortfall,
            "shortfall_float": float(shortfall),
        })
    assert len(class_rows) == 6
    shortfall_sum = sum(row["shortfall_float"] for row in class_rows)

    probs = [cpu_counts[name] / float(cpu_total) for name in TARGET_CLASSES]
    table = transition_table(probs)
    target_state = encode_state((N_MIN,) * len(TARGET_CLASSES))
    assert target_state == STATE_COUNT - 1
    expected_dispatches, iterations = expected_dispatches_to_cover(table, target_state)
    assert iterations > 0
    lower_bound = N_MIN / (TASKS_PER_DISPATCH * (1.0 / cpu_total))
    assert abs(lower_bound - 31.5) < 1e-12
    assert expected_dispatches > lower_bound
    assert expected_dispatches <= float(M_MAX)

    coverage = coverage_probability_by(table, M_MAX, target_state)
    assert 0.0 < coverage < 1.0
    assert abs(coverage - (1.0 - shortfall_sum)) < 0.01

    verify_manifest_run_ids(oa.P617_RESULTS)
    walls = measured_walls_from_archives(oa)
    for run in oa.P617_RUNS:
        assert abs(walls[run]["repeat"] - EXPECTED_REPEAT_WALL[run]) < 0.01, (
            "repeat wall %s: %.6f != %.3f" % (run, walls[run]["repeat"], EXPECTED_REPEAT_WALL[run])
        )
    ratio = R_CHOSEN / float(R_BASE_REPEAT)
    assert ratio == 2.0
    projected_r1024 = {run: ratio * walls[run]["repeat"] for run in oa.P617_RUNS}
    dispatch_walls = {}
    for run in oa.P617_RUNS:
        w512 = walls[run]["repeat"]
        w1024 = projected_r1024[run]
        dispatch_walls[run] = P617_DURATION_SECONDS[run]["repeat"] + (w1024 - w512)
        assert abs(dispatch_walls[run] - EXPECTED_DISPATCH_WALL[run]) < 0.01, (
            "dispatch wall %s: %.6f != %.3f"
            % (run, dispatch_walls[run], EXPECTED_DISPATCH_WALL[run])
        )
    mean_dispatch = sum(dispatch_walls[run] for run in oa.P617_RUNS) / float(len(oa.P617_RUNS))
    assert abs(mean_dispatch - EXPECTED_MEAN_DISPATCH) < 0.01

    expected_cost_seconds = expected_dispatches * mean_dispatch
    cap_cost_seconds = M_MAX * mean_dispatch
    assert expected_cost_seconds < cap_cost_seconds

    lines = []
    lines.append("P624 class stratification and coverage plan check: PASS")
    lines.append(
        "class normalization: trim; strip trailing \" (<N> logical cores)\"; collapse internal "
        "whitespace; case-sensitive; %d/%d archived tasks parsed -> %d/%d classes "
        "(case-fold collisions %d/%d)"
        % (cpu_total, cpu_total, len(cpu_counts), len(cpu_counts),
           casefold_collisions, len(cpu_counts))
    )
    lines.append(
        "class table: "
        + "; ".join(
            "%s %d/%d (%.1f%%)"
            % (name, cpu_counts[name], cpu_total, cpu_counts[name] * 100.0 / cpu_total)
            for name in targets
        )
    )
    lines.append(
        "n_min = %d valid tasks per class = %d primary dispatch + %d repeats (SS8(a)); "
        "letter additionally requires >=1 valid Job W task and >=1 valid Job R task of the class"
        % (N_MIN, SS8A_PRIMARY, SS8A_REPEATS)
    )
    lines.append(
        "target classes = all %d classes observed in the %d archived tasks; never-observed "
        "classes are logged descriptively and are not stopping targets; a class not seen in "
        "%d dispatches stays \"not observed\"" % (len(TARGET_CLASSES), cpu_total, M_MAX)
    )
    lines.append(
        "dispatch model: 1 dispatch = %d task draws (Job W, Job R); conditional i.i.d. "
        "multinomial per task with p = k/%d (estimate from %d tasks: nonstationary, not a "
        "guarantee); M = %d" % (TASKS_PER_DISPATCH, cpu_total, cpu_total, M_MAX)
    )
    lines.append(
        "target coverage P(all %d targets >= n_min by M=%d; %d task draws) = %.6f "
        "(exact-state DP)" % (len(TARGET_CLASSES), M_MAX, n_draws, coverage)
    )
    for row in class_rows:
        lines.append(
            "  %s: p = %d/%d (%.1f%%); expected tasks at M=%d = 2M*k/%d = %d/%d (%.1f); "
            "P(shortfall < %d) = %.6f = %d/%d"
            % (row["name"], row["k"], cpu_total, row["k"] * 100.0 / cpu_total,
               M_MAX, cpu_total,
               row["expected_tasks"].numerator, row["expected_tasks"].denominator,
               float(row["expected_tasks"]),
               N_MIN, row["shortfall_float"],
               row["shortfall"].numerator, row["shortfall"].denominator)
        )
    lines.append(
        "expected dispatches to cover all %d targets = %.4f (DP, %d task draws per dispatch)"
        % (len(TARGET_CLASSES), expected_dispatches, TASKS_PER_DISPATCH)
    )
    duration_parts = []
    for run in oa.P617_RUNS:
        d = P617_DURATION_SECONDS[run]
        duration_parts.append(
            "%s=%d run=%ds warm=%ds repeat=%ds"
            % (run, P617_RUN_IDS[run], d["run"], d["warm"], d["repeat"])
        )
    lines.append(
        "P617 archived durations (read-only gh run view; run ids cross-checked against "
        "manifest.sha256.json): " + "; ".join(duration_parts)
    )
    warm_text = "/".join("%.3f" % walls[run]["warm"] for run in oa.P617_RUNS)
    r512_text = "/".join("%.3f" % walls[run]["repeat"] for run in oa.P617_RUNS)
    r1024_text = "/".join("%.3f" % projected_r1024[run] for run in oa.P617_RUNS)
    lines.append(
        "P617 archive measured wall (%d reps x %d arm medians, raw.jsonl): warm=%s s; "
        "repeat R=%d=%s s -> R=%d=%s s (%s)"
        % (REPS_80, len(P617_ARMS), warm_text, R_BASE_REPEAT, r512_text,
           R_CHOSEN, r1024_text, "/".join(oa.P617_RUNS))
    )
    projected_text = "/".join("%.3f" % dispatch_walls[run] for run in oa.P617_RUNS)
    lines.append(
        "P624 projected dispatch wall = P617 repeat job duration + (R=%d - R=%d measured wall): "
        "%s s; mean %.3f s = %.3f min"
        % (R_CHOSEN, R_BASE_REPEAT, projected_text, mean_dispatch, mean_dispatch / 60.0)
    )
    lines.append(
        "cost: expected %.4f x %.3f s = %.1f s = %.2f h; cap M=%d x %.3f s = %.1f s = %.2f h"
        % (expected_dispatches, mean_dispatch, expected_cost_seconds,
           expected_cost_seconds / 3600.0, M_MAX, mean_dispatch,
           cap_cost_seconds, cap_cost_seconds / 3600.0)
    )
    lines.append("P624 class plan check: PASS")

    return {
        "lines": lines,
        "cpu_counts": dict(cpu_counts),
        "cpu_total": cpu_total,
        "casefold_collisions": casefold_collisions,
        "class_rows": class_rows,
        "expected_dispatches": expected_dispatches,
        "iterations": iterations,
        "coverage": coverage,
        "walls": walls,
        "projected_r1024": projected_r1024,
        "dispatch_walls": dispatch_walls,
        "mean_dispatch": mean_dispatch,
        "expected_cost_seconds": expected_cost_seconds,
        "cap_cost_seconds": cap_cost_seconds,
    }


def run_assertions(result):
    lines = result["lines"]
    assert len(lines) == 19, "expected 19 canonical lines, got %d" % len(lines)
    assert lines[0] == "P624 class stratification and coverage plan check: PASS"
    assert lines[-1] == "P624 class plan check: PASS"
    assert result["cpu_total"] == 21
    assert len(result["cpu_counts"]) == 6
    assert set(result["cpu_counts"]) == set(TARGET_CLASSES)
    assert result["casefold_collisions"] == 0
    assert len(result["class_rows"]) == 6
    assert [row["k"] for row in result["class_rows"]] == [7, 6, 3, 2, 2, 1]
    assert result["expected_dispatches"] > 31.5
    assert result["expected_dispatches"] <= float(M_MAX)
    assert 0.0 < result["coverage"] < 1.0
    shortfall_sum = sum(row["shortfall_float"] for row in result["class_rows"])
    assert abs(result["coverage"] - (1.0 - shortfall_sum)) < 0.01
    for run in ("run2", "rep1", "rep2"):
        assert abs(result["walls"][run]["repeat"] - EXPECTED_REPEAT_WALL[run]) < 0.01
        assert abs(result["dispatch_walls"][run] - EXPECTED_DISPATCH_WALL[run]) < 0.01
    assert abs(result["mean_dispatch"] - EXPECTED_MEAN_DISPATCH) < 0.01
    assert abs(result["expected_cost_seconds"]
               - result["expected_dispatches"] * result["mean_dispatch"]) < 1e-9
    assert abs(result["cap_cost_seconds"] - M_MAX * result["mean_dispatch"]) < 1e-9


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="P624 class stratification and coverage plan check (Revision 2).")
    parser.add_argument("--check", action="store_true",
                        help="assert every figure and print the canonical plan lines")
    parser.add_argument("--selftest", action="store_true",
                        help="same assertions as --check with a selftest OK line")
    args = parser.parse_args(argv)
    result = build_plan()
    run_assertions(result)
    for line in result["lines"]:
        print(line)
    if args.selftest:
        print(
            "selftest OK: %d canonical lines, class table, coverage DP and P617 duration/cost "
            "verified" % len(result["lines"])
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
