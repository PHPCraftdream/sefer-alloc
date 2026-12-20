#!/usr/bin/env python3
"""P622 outcome-fold check (task #543): machine-enumerates the frozen folding
rule of `docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` section 4.

Stdlib only, no data, no measurement, no I/O beyond stdout. Encodes the §4
rules VERBATIM:

  - priority: INVALID > (d) > (a) > (b) > (c); any INVALID anywhere => the
    slot verdict is INVALID - RETURNED TO OWNER; a (d) failure => STOP (do
    not build S1/S2);
  - any NO among (a),(b),(c) => STOP, naming the FIRST tripped rule in the
    precedence (a) > (b) > (c);
  - CONTINUE iff all three are YES or the only MIXED is on (a) - exactly
    {YYY, MYY};
  - RETURN TO OWNER iff (b) or (c) is MIXED with no NO anywhere;
  - CONTINUE-branch sub-routes of the §3.2 L-selection procedure:
    "L not found in 1..=64" and "cap reached" => RETURN TO OWNER;
  - TIME-anchor axis (§2.5/§4 frozen decision): anchor in
    {in_window, out_after_two_repeats}; out_after_two_repeats NEVER changes
    a verdict - it only sets the TIME=UNKNOWN flag (with the owner advisory)
    on the CONTINUE rows;
  - provisional-L0 route (§3.1-b, frozen): a ROUTE of the L-procedure on top
    of the base cube - if (b) is the FIRST tripped stop rule ((a) is YES or
    MIXED, (c) is not NO) and the §3.2 L-scan finds a qualifying
    L in 1..=64, the STOP row is rerouted to RETURN TO OWNER ("provisional
    L0 suspect"); if no L qualifies, the (b)-STOP stands; (a)- or
    (c)-first STOP rows are never rerouted.

The script asserts, via `assert`, that every combination lands in exactly
one row, prints the table and the final partition, and prints the route
reroutes separately so the base identity 27 = 19 STOP + 2 CONTINUE +
6 RETURN stays intact (§4). Self-test includes negative cases.
"""

import argparse
import itertools
import sys

ANSWERS = ("YES", "NO", "MIXED")
ANCHORS = ("in_window", "out_after_two_repeats")

# Row labels (exactly one per evaluation).
INVALID_ROW = "INVALID - RETURNED TO OWNER"
STOP_D = "STOP (d)"
STOP_A = "STOP (a)"
STOP_B = "STOP (b)"
STOP_C = "STOP (c)"
CONTINUE = "CONTINUE"
RETURN = "RETURN TO OWNER"

# Route/flag labels.
L_SUB_NOT_FOUND = "L not found in 1..=64"
L_SUB_CAP_REACHED = "cap reached"
L0_ROUTE = "provisional L0 suspect"
TIME_UNKNOWN = "TIME=UNKNOWN"


def fold(a, b, c, invalid=False, d_pass=True, anchor="in_window",
         l_sub_route=None, l0_qualifies=False):
    """Fold one outcome assignment. Returns (verdict, flag, route).

    `l_sub_route` in {None, L_SUB_NOT_FOUND, L_SUB_CAP_REACHED} is the §3.2
    L-selection sub-route of the CONTINUE branch. `l0_qualifies` is the §3.2
    L-scan result feeding the §3.1-b provisional-L0 route (applied only to
    rows whose first tripped stop rule is (b)).
    """
    assert anchor in ANCHORS, anchor
    assert l_sub_route in (None, L_SUB_NOT_FOUND, L_SUB_CAP_REACHED)
    # Priority 1: any INVALID anywhere.
    if invalid:
        return INVALID_ROW, "", None
    # Priority 2: the (d) classification contract.
    if not d_pass:
        return STOP_D, "", None
    # The 27-cell cube rules.
    if "NO" in (a, b, c):
        if a == "NO":
            verdict, flag = STOP_A, ""
        elif b == "NO":
            verdict, flag = STOP_B, ""
        else:
            verdict, flag = STOP_C, ""
        route = None
        # §3.1-b provisional-L0 route: only a (b)-first STOP row, and only
        # when (a) is not NO and (c) is not NO and the L-scan qualifies.
        if verdict == STOP_B and a != "NO" and c != "NO" and l0_qualifies:
            verdict, route = RETURN, L0_ROUTE
        return verdict, flag, route
    # No NO anywhere: CONTINUE iff {YYY, MYY}, else RETURN.
    if b == "MIXED" or c == "MIXED":
        return RETURN, "", None
    # CONTINUE branch; the §3.2 sub-routes return to the owner pre-freeze.
    if l_sub_route is not None:
        return RETURN, "", l_sub_route
    # TIME-anchor axis: informative flag, never a verdict change (§4).
    flag = TIME_UNKNOWN if anchor == "out_after_two_repeats" else ""
    return CONTINUE, flag, None


def row_predicates(a, b, c, invalid, d_pass):
    """Independent one-row predicates over the base cube (no routes)."""
    preds = {
        "invalid": invalid,
        "d_fail": (not invalid) and (not d_pass),
        "has_no": (not invalid) and d_pass and ("NO" in (a, b, c)),
        "continue": (not invalid) and d_pass and ("NO" not in (a, b, c))
                    and not (b == "MIXED" or c == "MIXED"),
        "return": (not invalid) and d_pass and ("NO" not in (a, b, c))
                  and (b == "MIXED" or c == "MIXED"),
    }
    return preds


def selftest():
    # Base cube: every one of the 27 lands in exactly one row.
    counts = {INVALID_ROW: 0, STOP_D: 0, STOP_A: 0, STOP_B: 0, STOP_C: 0,
              CONTINUE: 0, RETURN: 0}
    continue_set = set()
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        preds = row_predicates(a, b, c, invalid=False, d_pass=True)
        assert sum(preds.values()) == 1, (a, b, c, preds)
        v, flag, route = fold(a, b, c)
        assert route is None and flag == "", (a, b, c, v, flag, route)
        counts[v] += 1
        if v == CONTINUE:
            continue_set.add((a, b, c))
    assert counts == {INVALID_ROW: 0, STOP_D: 0, STOP_A: 9, STOP_B: 6,
                      STOP_C: 4, CONTINUE: 2, RETURN: 6}, counts
    assert counts[STOP_A] + counts[STOP_B] + counts[STOP_C] == 19
    assert continue_set == {("YES", "YES", "YES"), ("MIXED", "YES", "YES")}

    # Anchor axis: verdict-invariant across both anchor values (54 = 27 x 2
    # evaluations, each exactly one row); the flag flips only on CONTINUE.
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        v0, f0, r0 = fold(a, b, c, anchor="in_window")
        v1, f1, r1 = fold(a, b, c, anchor="out_after_two_repeats")
        assert v0 == v1 and r0 == r1, (a, b, c)
        if v0 == CONTINUE:
            assert f0 == "" and f1 == TIME_UNKNOWN
        else:
            assert f0 == "" and f1 == ""

    # Priority: INVALID anywhere wins, even over all-YES and a (d) failure.
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        v, _, _ = fold(a, b, c, invalid=True)
        assert v == INVALID_ROW
        v, _, _ = fold(a, b, c, invalid=True, d_pass=False)
        assert v == INVALID_ROW
    # (d) failure is STOP whenever there is no INVALID.
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        v, _, _ = fold(a, b, c, d_pass=False)
        assert v == STOP_D

    # Precedence inside the NO rows: (a) > (b) > (c).
    assert fold("NO", "NO", "NO")[0] == STOP_A
    assert fold("MIXED", "NO", "NO")[0] == STOP_B
    assert fold("YES", "MIXED", "NO")[0] == STOP_C
    assert fold("NO", "MIXED", "MIXED")[0] == STOP_A

    # MIXED rows: (b)/(c) MIXED without NO => RETURN; (a)-only MIXED does not.
    assert fold("YES", "MIXED", "YES")[0] == RETURN
    assert fold("MIXED", "YES", "MIXED")[0] == RETURN
    assert fold("MIXED", "YES", "YES")[0] == CONTINUE

    # Negative cases for the §3.2 sub-routes (CONTINUE branch only).
    assert fold("YES", "YES", "YES", l_sub_route=L_SUB_NOT_FOUND) == \
        (RETURN, "", L_SUB_NOT_FOUND)
    assert fold("MIXED", "YES", "YES", l_sub_route=L_SUB_CAP_REACHED) == \
        (RETURN, "", L_SUB_CAP_REACHED)
    # A sub-route must never rescue or alter a RETURN/STOP row.
    assert fold("YES", "MIXED", "YES", l_sub_route=L_SUB_NOT_FOUND) == \
        (RETURN, "", None)
    assert fold("NO", "YES", "YES", l_sub_route=L_SUB_NOT_FOUND) == \
        (STOP_A, "", None)

    # Negative cases for the §3.1-b provisional-L0 route.
    # (b)-first STOP with a qualifying L => rerouted RETURN; without => STOP.
    assert fold("YES", "NO", "YES", l0_qualifies=True) == \
        (RETURN, "", L0_ROUTE)
    assert fold("YES", "NO", "MIXED", l0_qualifies=True) == \
        (RETURN, "", L0_ROUTE)
    assert fold("YES", "NO", "YES", l0_qualifies=False) == (STOP_B, "", None)
    # (a)-first and (c)-first STOP rows are never rerouted, whatever the scan.
    assert fold("NO", "NO", "YES", l0_qualifies=True) == (STOP_A, "", None)
    assert fold("YES", "MIXED", "NO", l0_qualifies=True) == (STOP_C, "", None)
    assert fold("YES", "NO", "NO", l0_qualifies=True) == (STOP_B, "", None)
    # The route never touches the anchor flag logic.
    v, f, r = fold("YES", "NO", "YES", anchor="out_after_two_repeats",
                   l0_qualifies=True)
    assert (v, f, r) == (RETURN, "", L0_ROUTE)

    # Default-mode (no arguments) output text: the false "0 CONTINUE" line
    # must never come back, and the printed partition/anchor values are
    # frozen (P622 §4: 27 = 19 + 2 + 6; the TIME=UNKNOWN flag exists on the
    # 2 CONTINUE combinations under anchor = out_after_two_repeats).
    text = "\n".join(default_report_lines())
    assert "Partition: 27 = 19 STOP + 2 CONTINUE + 6 RETURN" in text, text
    anchor_lines = [ln for ln in text.splitlines()
                    if "CONTINUE combinations" in ln]
    assert len(anchor_lines) == 1 and \
        "TIME=UNKNOWN flag set on the 2 CONTINUE combinations only." \
        in anchor_lines[0], anchor_lines
    assert "0 CONTINUE" not in text, text

    print("selftest OK: base cube 27 = 19 STOP + 2 CONTINUE + 6 RETURN;")
    print("anchor axis verdict-invariant on 54 evaluations; INVALID/(d)")
    print("priority, NO-precedence, sub-routes and the provisional-L0")
    print("route all behave as §4/§3.1-b/§3.2 freeze them (incl. negatives).")


def default_report_lines():
    """Lines printed by the no-argument mode (table + partition + routes)."""
    lines = []
    append = lines.append
    append("P622 §4 outcome-fold enumeration (base cube, no routes,")
    append("anchor = in_window):")
    header = "  (a)    (b)    (c)   | verdict"
    append(header)
    append("  " + "-" * (len(header) - 2))
    counts = {INVALID_ROW: 0, STOP_D: 0, STOP_A: 0, STOP_B: 0, STOP_C: 0,
              CONTINUE: 0, RETURN: 0}
    continue_combos = []
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        v, _, r = fold(a, b, c)
        assert r is None, (a, b, c, r)
        counts[v] += 1
        # The printed table shows the in_window state (no flag); the flag is
        # a property of the anchor axis, so its count is evaluated at
        # anchor = out_after_two_repeats on the CONTINUE combinations (§4).
        if v == CONTINUE:
            continue_combos.append("".join(x[0] for x in (a, b, c)))
            assert fold(a, b, c,
                        anchor="out_after_two_repeats")[1] == TIME_UNKNOWN, \
                (a, b, c)
        else:
            assert fold(a, b, c,
                        anchor="out_after_two_repeats")[1] == "", (a, b, c)
        append("  {:<6} {:<6} {:<6} | {}".format(a, b, c, v))
    append("")
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        v0, f0, _ = fold(a, b, c, anchor="in_window")
        v1, f1, _ = fold(a, b, c, anchor="out_after_two_repeats")
        assert v0 == v1, (a, b, c)
        assert f1 == (TIME_UNKNOWN if v0 == CONTINUE else ""), (a, b, c, f1)
    flagged = sum(1 for combo in continue_combos)
    assert flagged == counts[CONTINUE]
    append("anchor axis checked: 54 evaluations (27 x 2), verdict-invariant;")
    append("TIME=UNKNOWN flag set on the {} CONTINUE combinations only."
           .format(flagged))
    append("")
    append("Partition: 27 = {} STOP + {} CONTINUE + {} RETURN".format(
        counts[STOP_A] + counts[STOP_B] + counts[STOP_C],
        counts[CONTINUE], counts[RETURN]))
    append("  STOP:     {} (a) + {} (b) + {} (c)".format(
        counts[STOP_A], counts[STOP_B], counts[STOP_C]))
    append("  CONTINUE: {} ({})".format(
        counts[CONTINUE], ", ".join(sorted(continue_combos))))
    append("  RETURN:   {}".format(counts[RETURN]))
    append("")

    append("Routes of the L-procedure (layered on the base cube, §4):")
    reroutes = 0
    for a, b, c in itertools.product(ANSWERS, repeat=3):
        base = fold(a, b, c)[0]
        sub_v, _, sub_r = fold(a, b, c, l_sub_route=L_SUB_NOT_FOUND)
        if base == CONTINUE and sub_r == L_SUB_NOT_FOUND:
            append('  {} -> RETURN TO OWNER ("L not found in 1..=64")'
                   .format("".join(x[0] for x in (a, b, c))))
        v, _, r = fold(a, b, c, l0_qualifies=True)
        if base == STOP_B and r == L0_ROUTE:
            reroutes += 1
            append("  {} -> RETURN TO OWNER ({}): (b)-first STOP rerouted"
                   .format("".join(x[0] for x in (a, b, c)), L0_ROUTE))
    sub2 = fold("MIXED", "YES", "YES", l_sub_route=L_SUB_CAP_REACHED)
    assert sub2[2] == L_SUB_CAP_REACHED
    append('  MYY -> RETURN TO OWNER ("cap reached")  [same rule as above]')
    append("  (b)-first STOP rows reroutable by a qualifying L-scan: {}"
           .format(reroutes))
    return lines


def main():
    ap = argparse.ArgumentParser(
        description="P622 §4 outcome-fold enumeration check (stdlib only).")
    ap.add_argument("--selftest", action="store_true",
                    help="run assertions (incl. negative cases) and exit")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0

    for line in default_report_lines():
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
