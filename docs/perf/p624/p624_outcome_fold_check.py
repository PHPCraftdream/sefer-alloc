#!/usr/bin/env python3
"""P624 slot outcome-fold table checker (task #545).

Machine-enumerates and asserts the P624 slot outcome-fold table described in
docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md section 4.

Encoding (verbatim):
  outcomes: VOID = "VOID (no letter)", D = "D", X = "X", Y = "Y", Z' = "Z'"
  axes:
    status  in ("VALID", "ORACLE_INVALID", "CPU_CAP_EXHAUSTED")
    d       four independent Job-W D-trigger booleans (d_i, d_ii, d_iii, d_iv)
    prereqs five independent Job-R prerequisite booleans
            (r_anchor, r_wall, r_width, r_shape, r_residual)
    s_state in ("LOW", "HIGH", "MID")

Priority order of fold(status, d, prereqs, s_state):
  1. status != "VALID"                    -> VOID (no letter)
  2. any(d)                               -> D
  3. not all(prereqs)                     -> Z'
  4. s_state == "LOW"                     -> X
  5. s_state == "HIGH"                    -> Y
  6. otherwise (MID)                      -> Z'

This script folds ONLY the P624 slot. The P617 archived letters are not part
of this fold.

Run with: python -B -I -X utf8 docs/perf/p624/p624_outcome_fold_check.py --check
Default mode prints the readable case table plus the canonical lines.
--check runs every assertion and prints the canonical lines; on failure the
assertion raises and the process exits non-zero.
--selftest runs the same assertions and prints "selftest OK: ...".
"""

import argparse
import itertools

VOID = "VOID (no letter)"
D = "D"
X = "X"
Y = "Y"
ZPRIME = "Z'"

OUTCOMES = (VOID, D, X, Y, ZPRIME)
STATUSES = ("VALID", "ORACLE_INVALID", "CPU_CAP_EXHAUSTED")
S_STATES = ("LOW", "HIGH", "MID")
D_TRIGGER_NAMES = ("d_i", "d_ii", "d_iii", "d_iv")
PREREQ_NAMES = ("r_anchor", "r_wall", "r_width", "r_shape", "r_residual")

ALL_D_FALSE = (False, False, False, False)
ALL_D_TRUE = (True, True, True, True)
ALL_P_FALSE = (False, False, False, False, False)
ALL_P_TRUE = (True, True, True, True, True)


def fold(status, d, prereqs, s_state):
    """Single source of truth for the P624 slot outcome fold."""
    assert status in STATUSES, "unknown status: %r" % (status,)
    assert s_state in S_STATES, "unknown s_state: %r" % (s_state,)
    assert len(d) == 4, "expected 4 D triggers, got %d" % (len(d),)
    assert len(prereqs) == 5, "expected 5 R prerequisites, got %d" % (len(prereqs),)
    if status != "VALID":
        return VOID
    if any(d):
        return D
    if not all(prereqs):
        return ZPRIME
    if s_state == "LOW":
        return X
    if s_state == "HIGH":
        return Y
    return ZPRIME


def d_single(index):
    return tuple(k == index for k in range(4))


def prereq_single_false(index):
    return tuple(k != index for k in range(5))


def enumerate_fold():
    """Enumerate all 3 * 16 * 32 * 3 = 4608 axis combinations.

    Every combination is checked against independent mutually exclusive and
    exhaustive priority guards, and the fold() result is asserted equal to
    the unique matching guard. No combination is uncovered or ambiguous.
    """
    table = {}
    counts = {outcome: 0 for outcome in OUTCOMES}
    valid_counts = {outcome: 0 for outcome in OUTCOMES}
    layer_counts = {
        "void": 0,
        "d": 0,
        "prereq": 0,
        "x": 0,
        "y": 0,
        "z_mid": 0,
    }
    valid_total = 0

    for status in STATUSES:
        for d in itertools.product((False, True), repeat=4):
            for prereqs in itertools.product((False, True), repeat=5):
                for s_state in S_STATES:
                    key = (status, d, prereqs, s_state)
                    any_d = any(d)
                    no_d = not any_d
                    all_pre = all(prereqs)
                    guards = (
                        ("void", status != "VALID", VOID),
                        ("d", status == "VALID" and any_d, D),
                        ("prereq", status == "VALID" and no_d and not all_pre, ZPRIME),
                        ("x", status == "VALID" and no_d and all_pre and s_state == "LOW", X),
                        ("y", status == "VALID" and no_d and all_pre and s_state == "HIGH", Y),
                        ("z_mid", status == "VALID" and no_d and all_pre and s_state == "MID", ZPRIME),
                    )
                    hits = [(name, outcome) for name, cond, outcome in guards if cond]
                    assert len(hits) == 1, "uncovered or ambiguous case %r: %r" % (key, hits)
                    outcome = fold(status, d, prereqs, s_state)
                    assert outcome in OUTCOMES, "non-outcome %r for %r" % (outcome, key)
                    assert outcome == hits[0][1], "fold mismatch for %r: %r != %r" % (
                        key, outcome, hits[0][1],
                    )
                    table[key] = outcome
                    layer_counts[hits[0][0]] += 1
                    counts[outcome] += 1
                    if status == "VALID":
                        valid_total += 1
                        valid_counts[outcome] += 1

    evaluated = 3 * 16 * 32 * 3
    assert evaluated == 4608
    assert len(table) == evaluated, "table size %d != %d" % (len(table), evaluated)
    assert sum(counts.values()) == evaluated
    assert sum(layer_counts.values()) == evaluated
    return {
        "table": table,
        "counts": counts,
        "valid_counts": valid_counts,
        "layer_counts": layer_counts,
        "valid_total": valid_total,
        "evaluated": evaluated,
    }


def canonical_lines(stats):
    c = stats["counts"]
    vc = stats["valid_counts"]
    return [
        "P624 outcome fold check: PASS",
        "axes: status 3 x D-triggers 16 x R-prereqs 32 x S 3 = %d evaluations" % stats["evaluated"],
        "partition: %d = %d VOID + %d D + %d Z' + %d X + %d Y" % (
            stats["evaluated"], c[VOID], c[D], c[ZPRIME], c[X], c[Y],
        ),
        "valid rows: %d = %d D + %d Z' + %d X + %d Y (no uncovered case)" % (
            stats["valid_total"], vc[D], vc[ZPRIME], vc[X], vc[Y],
        ),
        "priority: VOID > D > Z' prerequisites > X/Y/Z' (D first suppresses X/Y/Z')",
        "negative cases: VOID-beats-D, D-beats-prereq/S, each-trigger, prereq-beats-S, X/Y/MID boundaries: PASS",
        "P617 archived letters are not part of this fold (this script folds the P624 slot only).",
    ]


CANONICAL_LINES = [
    "P624 outcome fold check: PASS",
    "axes: status 3 x D-triggers 16 x R-prereqs 32 x S 3 = 4608 evaluations",
    "partition: 4608 = 3072 VOID + 1440 D + 94 Z' + 1 X + 1 Y",
    "valid rows: 1536 = 1440 D + 94 Z' + 1 X + 1 Y (no uncovered case)",
    "priority: VOID > D > Z' prerequisites > X/Y/Z' (D first suppresses X/Y/Z')",
    "negative cases: VOID-beats-D, D-beats-prereq/S, each-trigger, prereq-beats-S, X/Y/MID boundaries: PASS",
    "P617 archived letters are not part of this fold (this script folds the P624 slot only).",
]


def case_table_lines(stats):
    layer = stats["layer_counts"]
    return [
        "P624 outcome fold case table (priority order, first matching rule wins):",
        "  1. status != VALID (ORACLE_INVALID or CPU_CAP_EXHAUSTED) -> VOID (no letter) [%d/4608]" % layer["void"],
        "  2. status == VALID, any Job-W D trigger (d_i..d_iv) -> D [%d/4608]" % layer["d"],
        "  3. status == VALID, no D trigger, any Job-R prereq false -> Z' [%d/4608]" % layer["prereq"],
        "  4. status == VALID, no D trigger, all 5 Job-R prereqs, S LOW (S_lo >= 0.50) -> X [%d/4608]" % layer["x"],
        "  5. status == VALID, no D trigger, all 5 Job-R prereqs, S HIGH (S_hi < 0.50) -> Y [%d/4608]" % layer["y"],
        "  6. status == VALID, no D trigger, all 5 Job-R prereqs, S MID -> Z' [%d/4608]" % layer["z_mid"],
    ]


def run_assertions(stats):
    counts = stats["counts"]
    valid_counts = stats["valid_counts"]
    table = stats["table"]

    # Outcome encoding: exactly five outcomes, no new letters.
    assert OUTCOMES == ("VOID (no letter)", "D", "X", "Y", "Z'")
    assert set(OUTCOMES) == {VOID, D, X, Y, ZPRIME}
    assert len(OUTCOMES) == 5 and len(set(OUTCOMES)) == 5
    assert VOID == "VOID (no letter)"

    # Full enumeration partition and valid-row accounting.
    assert stats["evaluated"] == 4608 == 3 * 16 * 32 * 3
    assert counts == {VOID: 3072, D: 1440, ZPRIME: 94, X: 1, Y: 1}
    assert sum(counts.values()) == 4608
    assert set(counts) == {VOID, D, X, Y, ZPRIME}
    assert stats["valid_total"] == 1536
    assert valid_counts == {VOID: 0, D: 1440, ZPRIME: 94, X: 1, Y: 1}
    assert stats["layer_counts"] == {
        "void": 3072,
        "d": 1440,
        "prereq": 93,
        "x": 1,
        "y": 1,
        "z_mid": 1,
    }
    assert sum(stats["layer_counts"].values()) == 4608

    # Every combination maps to exactly one outcome equal to fold().
    assert len(table) == 4608
    for key, outcome in table.items():
        assert outcome in OUTCOMES
        assert outcome == fold(*key), "table disagrees with fold() for %r" % (key,)

    # VOID beats D: all four D triggers true, invalid status, all prereq/S combos.
    for status in ("ORACLE_INVALID", "CPU_CAP_EXHAUSTED"):
        for prereqs in itertools.product((False, True), repeat=5):
            for s_state in S_STATES:
                out = fold(status, ALL_D_TRUE, prereqs, s_state)
                assert out == VOID
                assert out != D

    # D beats prerequisites and S: each single trigger alone.
    for i in range(4):
        trigger = d_single(i)
        for s_state in S_STATES:
            out = fold("VALID", trigger, ALL_P_FALSE, s_state)
            assert out == D
            assert out != ZPRIME and out != X and out != Y
        for s_state in ("LOW", "HIGH"):
            out = fold("VALID", trigger, ALL_P_TRUE, s_state)
            assert out == D
            assert out != X and out != Y and out != ZPRIME

    # Baselines: no trigger, all prereqs, S boundaries.
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW") == X
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "HIGH") == Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") == ZPRIME
    assert X != Y and X != ZPRIME and Y != ZPRIME

    # Prereq beats S: one prerequisite false, others true, LOW/HIGH -> Z'.
    for i in range(5):
        prereqs = prereq_single_false(i)
        for s_state in ("LOW", "HIGH"):
            out = fold("VALID", ALL_D_FALSE, prereqs, s_state)
            assert out == ZPRIME
            assert out != X and out != Y and out != D
        assert fold("VALID", ALL_D_FALSE, prereqs, "MID") == ZPRIME

    # Sanity cases from the design.
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW") == X
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW") == D
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "LOW") == ZPRIME
    assert fold("CPU_CAP_EXHAUSTED", d_single(1), ALL_P_TRUE, "LOW") == VOID
    assert fold("ORACLE_INVALID", d_single(1), ALL_P_TRUE, "LOW") == VOID

    # Negative cases: a broken fold fails these.
    # X must not win when D fires or any prerequisite fails.
    assert fold("VALID", d_single(0), ALL_P_TRUE, "LOW") != X
    assert fold("VALID", d_single(0), ALL_P_FALSE, "LOW") != X
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(0), "LOW") != X
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "HIGH") != Y
    # D must not fire when no trigger fires, even if a prerequisite fails.
    assert fold("VALID", ALL_D_FALSE, ALL_P_FALSE, "LOW") != D
    assert fold("VALID", ALL_D_FALSE, ALL_P_FALSE, "MID") != D
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "LOW") != D
    # X/Y/MID boundaries must be mutually exclusive.
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != X
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != D
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW") != Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "HIGH") != X
    # VOID must suppress D even when all triggers are true.
    assert fold("ORACLE_INVALID", ALL_D_TRUE, ALL_P_TRUE, "LOW") != D
    assert fold("CPU_CAP_EXHAUSTED", ALL_D_TRUE, ALL_P_TRUE, "HIGH") != D

    # Canonical report lines are exactly the frozen lines.
    assert canonical_lines(stats) == CANONICAL_LINES


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="P624 slot outcome-fold table checker (docs/perf/P624 design section 4).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="run all assertions and print the canonical report lines",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="run the same assertions and print selftest OK",
    )
    args = parser.parse_args(argv)

    stats = enumerate_fold()
    run_assertions(stats)

    if args.check or args.selftest:
        for line in canonical_lines(stats):
            print(line)
        if args.selftest:
            print(
                "selftest OK: %d evaluations, %d outcomes, exact partition and negative cases verified"
                % (stats["evaluated"], len(OUTCOMES))
            )
    else:
        for line in case_table_lines(stats):
            print(line)
        for line in canonical_lines(stats):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
