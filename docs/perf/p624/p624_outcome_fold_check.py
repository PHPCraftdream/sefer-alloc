#!/usr/bin/env python3
"""P624 slot outcome-fold table checker (task #545; Revision 2 amendment task #546).

Machine-enumerates and asserts the P624 slot outcome-fold table described in
docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md section 4, as
amended by Revision 2 (class-stratified outcome letters).

Revision 2 encoding:
  outcomes: VOID = "VOID (no letter)", D = "D", X = "X", Y = "Y", Z' = "Z'"
  axes:
    status   in ("VALID", "ORACLE_INVALID", "CLASS_UNDEFINED")
             O5r: the CPU class is recorded in every task; fail-closed only
             when the class is undefined/unparsed -> VOID; no class retry cap.
    class    is_9v74 boolean: True for class "EPYC 9V74" (AMD EPYC 9V74
             80-Core Processor), False for any other normalized CPU class.
    d        four Job-W D-trigger booleans (d_i, d_ii, d_iii, d_iv)
    prereqs  five independent Job-R prerequisite booleans
             (r_anchor, r_wall, r_width, r_shape, r_residual)
    s_state  in ("LOW", "HIGH", "MID")

D(ii) class scope (Revision 2):
  d_ii (d[1]) is an active D trigger ONLY for class AMD EPYC 9V74
  (is_9v74=True). On every other class d_ii is descriptive-only and never
  triggers D. The effective D flags are (d[0], d[1] and is_9v74, d[2], d[3]).

Priority order of fold(status, d, prereqs, s_state, is_9v74=True):
  1. status != "VALID"                    -> VOID (no letter)
  2. any(effective d)                     -> D
  3. not all(prereqs)                     -> Z'
  4. s_state == "LOW"                     -> X
  5. s_state == "HIGH"                    -> Y
  6. otherwise (MID)                      -> Z'

Stratification: the priority table VOID > D > Z' > X/Y is unchanged, but it is
applied WITHIN each normalized CPU class; each class is folded on its own.
The full enumeration covers 2 class axes x 3 statuses x 16 D-trigger tuples
x 32 R-prerequisite tuples x 3 S states = 9216 evaluations (4608 per class
axis).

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
STATUSES = ("VALID", "ORACLE_INVALID", "CLASS_UNDEFINED")
S_STATES = ("LOW", "HIGH", "MID")
CLASS_AXES = (True, False)
D_TRIGGER_NAMES = ("d_i", "d_ii", "d_iii", "d_iv")
PREREQ_NAMES = ("r_anchor", "r_wall", "r_width", "r_shape", "r_residual")

ALL_D_FALSE = (False, False, False, False)
ALL_D_TRUE = (True, True, True, True)
ALL_P_FALSE = (False, False, False, False, False)
ALL_P_TRUE = (True, True, True, True, True)


def fold(status, d, prereqs, s_state, is_9v74=True):
    """Single source of truth for the P624 slot outcome fold (Revision 2).

    Applied within one normalized CPU class. D(ii) (d[1]) is active only for
    class AMD EPYC 9V74 (is_9v74=True); on any other class it is
    descriptive-only and never triggers D.
    """
    assert status in STATUSES, "unknown status: %r" % (status,)
    assert s_state in S_STATES, "unknown s_state: %r" % (s_state,)
    assert len(d) == 4, "expected 4 D triggers, got %d" % (len(d),)
    assert len(prereqs) == 5, "expected 5 R prerequisites, got %d" % (len(prereqs),)
    assert isinstance(is_9v74, bool), "is_9v74 must be bool, got %r" % (is_9v74,)
    effective_d = (d[0], d[1] and is_9v74, d[2], d[3])
    if status != "VALID":
        return VOID
    if any(effective_d):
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
    """Enumerate all 2 * 3 * 16 * 32 * 3 = 9216 axis combinations.

    The two class axes are is_9v74=True (class AMD EPYC 9V74, where d_ii is an
    active D trigger) and is_9v74=False (any other class, where d_ii is
    descriptive-only and inactive). For EACH class axis all 3 * 16 * 32 * 3 =
    4608 combinations are checked against independent mutually exclusive and
    exhaustive priority guards computed from the effective D flags
    (d[0], d[1] and is_9v74, d[2], d[3]); the fold() result is asserted equal
    to the unique matching guard. No combination is uncovered or ambiguous.
    """
    per_class = {}
    for is_9v74 in CLASS_AXES:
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
                effective_d = (d[0], d[1] and is_9v74, d[2], d[3])
                for prereqs in itertools.product((False, True), repeat=5):
                    for s_state in S_STATES:
                        key = (status, d, prereqs, s_state)
                        any_d = any(effective_d)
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
                        assert len(hits) == 1, (
                            "uncovered or ambiguous case %r (is_9v74=%r): %r"
                            % (key, is_9v74, hits)
                        )
                        outcome = fold(status, d, prereqs, s_state, is_9v74=is_9v74)
                        assert outcome in OUTCOMES, "non-outcome %r for %r" % (outcome, key)
                        assert outcome == hits[0][1], (
                            "fold mismatch for %r (is_9v74=%r): %r != %r"
                            % (key, is_9v74, outcome, hits[0][1])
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
        assert valid_total == 16 * 32 * 3 == 1536
        per_class[is_9v74] = {
            "table": table,
            "counts": counts,
            "valid_counts": valid_counts,
            "layer_counts": layer_counts,
            "valid_total": valid_total,
            "evaluated": evaluated,
        }

    total = sum(per_class[is_9v74]["evaluated"] for is_9v74 in CLASS_AXES)
    assert total == 2 * 4608 == 9216
    assert set(per_class) == set(CLASS_AXES)
    return {"per_class": per_class, "evaluated": total}


def canonical_lines(stats):
    nine = stats["per_class"][True]
    other = stats["per_class"][False]
    c9, vc9 = nine["counts"], nine["valid_counts"]
    co, vco = other["counts"], other["valid_counts"]
    return [
        "P624 outcome fold check: PASS",
        "class axes: 2 (EPYC 9V74, other) x status 3 x D-triggers 16 x R-prereqs 32 x S 3 = "
        "%d evaluations (%d per class axis)" % (stats["evaluated"], nine["evaluated"]),
        "EPYC 9V74 partition: %d = %d VOID + %d D + %d Z' + %d X + %d Y" % (
            nine["evaluated"], c9[VOID], c9[D], c9[ZPRIME], c9[X], c9[Y],
        ),
        "EPYC 9V74 valid rows: %d = %d D + %d Z' + %d X + %d Y (no uncovered case)" % (
            nine["valid_total"], vc9[D], vc9[ZPRIME], vc9[X], vc9[Y],
        ),
        "other-class partition: %d = %d VOID + %d D + %d Z' + %d X + %d Y "
        "(d_ii descriptive-only, not a trigger)" % (
            other["evaluated"], co[VOID], co[D], co[ZPRIME], co[X], co[Y],
        ),
        "other-class valid rows: %d = %d D + %d Z' + %d X + %d Y (no uncovered case)" % (
            other["valid_total"], vco[D], vco[ZPRIME], vco[X], vco[Y],
        ),
        "priority: VOID > D > Z' prerequisites > X/Y/Z' "
        "(D first suppresses X/Y/Z'; applied within each class)",
        "negative cases: VOID-beats-D, D-beats-prereq/S, each-trigger, "
        "d_ii-inactive-on-other-class, prereq-beats-S, X/Y/MID boundaries: PASS",
        "P617 archived letters are not part of this fold (this script folds the P624 slot only).",
    ]


CANONICAL_LINES = [
    "P624 outcome fold check: PASS",
    "class axes: 2 (EPYC 9V74, other) x status 3 x D-triggers 16 x R-prereqs 32 x S 3 = "
    "9216 evaluations (4608 per class axis)",
    "EPYC 9V74 partition: 4608 = 3072 VOID + 1440 D + 94 Z' + 1 X + 1 Y",
    "EPYC 9V74 valid rows: 1536 = 1440 D + 94 Z' + 1 X + 1 Y (no uncovered case)",
    "other-class partition: 4608 = 3072 VOID + 1344 D + 188 Z' + 2 X + 2 Y "
    "(d_ii descriptive-only, not a trigger)",
    "other-class valid rows: 1536 = 1344 D + 188 Z' + 2 X + 2 Y (no uncovered case)",
    "priority: VOID > D > Z' prerequisites > X/Y/Z' "
    "(D first suppresses X/Y/Z'; applied within each class)",
    "negative cases: VOID-beats-D, D-beats-prereq/S, each-trigger, "
    "d_ii-inactive-on-other-class, prereq-beats-S, X/Y/MID boundaries: PASS",
    "P617 archived letters are not part of this fold (this script folds the P624 slot only).",
]


def case_table_lines(stats):
    nine = stats["per_class"][True]
    other = stats["per_class"][False]

    def both(key):
        return "EPYC 9V74 %d/%d, other %d/%d" % (
            nine["layer_counts"][key], nine["evaluated"],
            other["layer_counts"][key], other["evaluated"],
        )

    return [
        "P624 outcome fold case table (priority order, first matching rule wins; "
        "applied within each normalized CPU class):",
        "  1. status != VALID (ORACLE_INVALID or CLASS_UNDEFINED; O5r class "
        "recorded per task, no class retry cap) -> VOID (no letter) [%s]" % both("void"),
        "  2. status == VALID, any active Job-W D trigger (d_i, d_iii, d_iv; "
        "d_ii only for class AMD EPYC 9V74) -> D [%s]" % both("d"),
        "  3. status == VALID, no active D trigger, any Job-R prereq false -> Z' [%s]"
        % both("prereq"),
        "  4. status == VALID, no active D trigger, all 5 Job-R prereqs, "
        "S LOW (S_lo >= 0.50) -> X [%s]" % both("x"),
        "  5. status == VALID, no active D trigger, all 5 Job-R prereqs, "
        "S HIGH (S_hi < 0.50) -> Y [%s]" % both("y"),
        "  6. status == VALID, no active D trigger, all 5 Job-R prereqs, "
        "S MID -> Z' [%s]" % both("z_mid"),
    ]


def run_assertions(stats):
    nine = stats["per_class"][True]
    other = stats["per_class"][False]

    # Outcome encoding: exactly five outcomes, no new letters.
    assert OUTCOMES == ("VOID (no letter)", "D", "X", "Y", "Z'")
    assert set(OUTCOMES) == {VOID, D, X, Y, ZPRIME}
    assert len(OUTCOMES) == 5 and len(set(OUTCOMES)) == 5
    assert VOID == "VOID (no letter)"

    # Status axis (Revision 2 / O5r): class recorded in every task; fail-closed
    # only when the class is undefined/unparsed; no class retry cap.
    assert STATUSES == ("VALID", "ORACLE_INVALID", "CLASS_UNDEFINED")
    assert "CPU_CAP_EXHAUSTED" not in STATUSES
    assert len(STATUSES) == 3
    assert CLASS_AXES == (True, False)

    # Full enumeration partition and valid-row accounting, per class axis.
    assert stats["evaluated"] == 9216 == 2 * 3 * 16 * 32 * 3
    assert nine["evaluated"] == 4608 == 3 * 16 * 32 * 3
    assert other["evaluated"] == 4608 == 3 * 16 * 32 * 3
    assert nine["counts"] == {VOID: 3072, D: 1440, ZPRIME: 94, X: 1, Y: 1}
    assert sum(nine["counts"].values()) == 4608
    assert set(nine["counts"]) == {VOID, D, X, Y, ZPRIME}
    assert nine["valid_total"] == 1536
    assert nine["valid_counts"] == {VOID: 0, D: 1440, ZPRIME: 94, X: 1, Y: 1}
    assert nine["layer_counts"] == {
        "void": 3072,
        "d": 1440,
        "prereq": 93,
        "x": 1,
        "y": 1,
        "z_mid": 1,
    }
    assert sum(nine["layer_counts"].values()) == 4608
    assert other["counts"] == {VOID: 3072, D: 1344, ZPRIME: 188, X: 2, Y: 2}
    assert sum(other["counts"].values()) == 4608
    assert set(other["counts"]) == {VOID, D, X, Y, ZPRIME}
    assert other["valid_total"] == 1536
    assert other["valid_counts"] == {VOID: 0, D: 1344, ZPRIME: 188, X: 2, Y: 2}
    assert other["layer_counts"] == {
        "void": 3072,
        "d": 1344,
        "prereq": 186,
        "x": 2,
        "y": 2,
        "z_mid": 2,
    }
    assert sum(other["layer_counts"].values()) == 4608

    # Every combination maps to exactly one outcome equal to fold() for its class axis.
    for is_9v74 in CLASS_AXES:
        table = stats["per_class"][is_9v74]["table"]
        assert len(table) == 4608
        for key, outcome in table.items():
            assert outcome in OUTCOMES
            assert outcome == fold(*key, is_9v74=is_9v74), (
                "table disagrees with fold() for %r (is_9v74=%r)" % (key, is_9v74)
            )

    # VOID beats D: all four D triggers true, invalid status, all prereq/S combos,
    # for both invalid statuses and both class axes.
    for status in ("ORACLE_INVALID", "CLASS_UNDEFINED"):
        for is_9v74 in CLASS_AXES:
            for prereqs in itertools.product((False, True), repeat=5):
                for s_state in S_STATES:
                    out = fold(status, ALL_D_TRUE, prereqs, s_state, is_9v74=is_9v74)
                    assert out == VOID
                    assert out != D

    # D beats prerequisites and S on class EPYC 9V74: each single trigger alone.
    for i in range(4):
        trigger = d_single(i)
        for s_state in S_STATES:
            out = fold("VALID", trigger, ALL_P_FALSE, s_state, is_9v74=True)
            assert out == D
            assert out != ZPRIME and out != X and out != Y
        for s_state in ("LOW", "HIGH"):
            out = fold("VALID", trigger, ALL_P_TRUE, s_state, is_9v74=True)
            assert out == D
            assert out != X and out != Y and out != ZPRIME

    # D(ii) (d[1]) is inactive on the other class: descriptive-only, never D.
    assert d_single(1) == (False, True, False, False)
    assert fold("VALID", d_single(1), ALL_P_FALSE, "LOW", is_9v74=False) == ZPRIME
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW", is_9v74=False) == X
    assert fold("VALID", d_single(1), ALL_P_TRUE, "HIGH", is_9v74=False) == Y
    assert fold("VALID", d_single(1), ALL_P_TRUE, "MID", is_9v74=False) == ZPRIME
    for s_state in S_STATES:
        out = fold("VALID", d_single(1), ALL_P_TRUE, s_state, is_9v74=False)
        assert out != D
        out = fold("VALID", d_single(1), ALL_P_FALSE, s_state, is_9v74=False)
        assert out == ZPRIME
        assert out != D
    for prereqs in itertools.product((False, True), repeat=5):
        for s_state in S_STATES:
            assert fold("VALID", d_single(1), prereqs, s_state, is_9v74=False) != D
    # D(ii) is active on class EPYC 9V74 (the default class axis).
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW") == D
    assert fold("VALID", d_single(1), ALL_P_FALSE, "LOW", is_9v74=True) == D

    # The other three triggers still fire on the other class.
    for i in (0, 2, 3):
        trigger = d_single(i)
        for s_state in S_STATES:
            assert fold("VALID", trigger, ALL_P_FALSE, s_state, is_9v74=False) == D
        for s_state in ("LOW", "HIGH"):
            assert fold("VALID", trigger, ALL_P_TRUE, s_state, is_9v74=False) == D

    # Baselines: no trigger, all prereqs, S boundaries, per class axis.
    for is_9v74 in CLASS_AXES:
        assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW", is_9v74=is_9v74) == X
        assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "HIGH", is_9v74=is_9v74) == Y
        assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID", is_9v74=is_9v74) == ZPRIME
    assert X != Y and X != ZPRIME and Y != ZPRIME

    # Prereq beats S: one prerequisite false, others true, LOW/HIGH -> Z'.
    for i in range(5):
        prereqs = prereq_single_false(i)
        for is_9v74 in CLASS_AXES:
            for s_state in ("LOW", "HIGH"):
                out = fold("VALID", ALL_D_FALSE, prereqs, s_state, is_9v74=is_9v74)
                assert out == ZPRIME
                assert out != X and out != Y and out != D
            assert fold("VALID", ALL_D_FALSE, prereqs, "MID", is_9v74=is_9v74) == ZPRIME

    # Sanity cases from the design (Revision 2).
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW") == X
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW") == D
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW", is_9v74=False) == X
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "LOW") == ZPRIME
    assert fold("CLASS_UNDEFINED", d_single(1), ALL_P_TRUE, "LOW") == VOID
    assert fold("ORACLE_INVALID", d_single(1), ALL_P_TRUE, "LOW") == VOID

    # Negative cases: a broken fold fails these.
    # X must not win when an active D fires or any prerequisite fails.
    assert fold("VALID", d_single(0), ALL_P_TRUE, "LOW") != X
    assert fold("VALID", d_single(0), ALL_P_FALSE, "LOW") != X
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW", is_9v74=False) == X
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(0), "LOW") != X
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "HIGH") != Y
    # D must not fire when no active trigger fires, even if a prerequisite fails.
    assert fold("VALID", ALL_D_FALSE, ALL_P_FALSE, "LOW") != D
    assert fold("VALID", ALL_D_FALSE, ALL_P_FALSE, "MID") != D
    assert fold("VALID", ALL_D_FALSE, prereq_single_false(4), "LOW") != D
    assert fold("VALID", d_single(1), ALL_P_FALSE, "HIGH", is_9v74=False) != D
    assert fold("VALID", d_single(1), ALL_P_TRUE, "LOW", is_9v74=False) != D
    # X/Y/MID boundaries must be mutually exclusive, per class axis.
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != X
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID") != D
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW") != Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "HIGH") != X
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW", is_9v74=False) == X
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "HIGH", is_9v74=False) == Y
    assert fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "MID", is_9v74=False) == ZPRIME
    # VOID must suppress D even when all triggers are true.
    assert fold("ORACLE_INVALID", ALL_D_TRUE, ALL_P_TRUE, "LOW") != D
    assert fold("CLASS_UNDEFINED", ALL_D_TRUE, ALL_P_TRUE, "HIGH") != D
    for status in ("ORACLE_INVALID", "CLASS_UNDEFINED"):
        for is_9v74 in CLASS_AXES:
            assert fold(status, ALL_D_TRUE, ALL_P_TRUE, "LOW", is_9v74=is_9v74) == VOID
            assert fold(status, ALL_D_TRUE, ALL_P_FALSE, "HIGH", is_9v74=is_9v74) == VOID
    # fold() rejects a non-bool class axis flag.
    try:
        fold("VALID", ALL_D_FALSE, ALL_P_TRUE, "LOW", is_9v74=1)
    except AssertionError:
        pass
    else:
        raise AssertionError("fold() must reject non-bool is_9v74")

    # Canonical report lines are exactly the frozen lines.
    assert canonical_lines(stats) == CANONICAL_LINES


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="P624 slot outcome-fold table checker (docs/perf/P624 design section 4, "
        "Revision 2 class-stratified).",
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
                "selftest OK: %d evaluations (2 class axes), %d outcomes, "
                "exact per-class partitions and negative cases verified"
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
