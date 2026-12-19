#!/usr/bin/env python3
"""P606 slot 2 mechanism rules — FROZEN-BEFORE-DATA constants and pure functions.

Single source of truth for the slot-2 digest (docs/perf/p606/p606_s2_digest.py,
written by a later chunk) and its selftests. English comments only; contains NO
data, NO I/O in the rule functions, and NO post-hoc thresholds.

Sources: docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md SS8(c), SS8(d),
SS9 (outcome 5), SS14 (synthetic controls). Fixed before any slot-2 data was
collected; values must never be edited after the slot runs.

Selftest:  python -B -I -X utf8 docs/perf/p606/p606_mech_rules.py --selftest
Exits 0 only if every assertion passes (fail-closed).
"""

# ---------------------------------------------------------------------------
# Frozen constants (design SS8; fixed BEFORE data)
# ---------------------------------------------------------------------------

#: Rule (c), condition 1: "residual disappeared" requires the median class-none
#: non-THP Rss to be at most 64 MiB = 65536 KiB. The 64 MiB threshold is ~11.7%
#: of the base arm's 562144 KiB median (BASE_NONE_MEDIAN_KIB below; slot 2
#: measured the base class-none median at 562132 KiB) — deliberately NOT
#: near-edge (P603 "honest but useless" near-edge lesson): the slot-2 run
#: confirmed the order-of-magnitude separation (base 562132 KiB vs
#: p606_u256k 3264 KiB, H1 CONFIRMED; no refutation occurred, so the former
#: pre-data "~543 MiB refutation" prediction stayed unused) —
#: docs/perf/P606_SLOT2_MECHANISM_RESULTS.md.
NONE_MED_MAX_KIB = 65536

#: Rule (c), condition 2: the class-none share of non-THP Rss must be at most
#: 0.10 (10%). Both conditions must hold simultaneously.
NONE_SHARE_MAX = 0.10

#: Rule (d), p256k band: "p606_p256k stays ~unchanged" iff its median
#: class-none non-THP Rss is within +/-10% of the base sefer_stack_b median
#: (i.e. within +/-P256K_BAND_ABS_FRACTION of BASE_NONE_MEDIAN_KIB) AND the
#: per-repeat min-max ranges of class-none for p256k and base OVERLAP.
#: Justification: P604 thp-arm repeat spread was 554216-613248 KiB, ~ +/-5.2%
#: around the medians; a +/-10% band is ~2x the observed spread, so it is
#: wide relative to run-to-run noise. Its lower edge (~505929 KiB) sits ~7.7x
#: above the 65536 KiB rule-(c) pass ceiling — the band cannot flip a rule-(c)
#: verdict and is not near-edge (P603 lesson).
P256K_BAND_REL = 0.10

#: Rule (d), H1 refutation margin: H1 REFUTED iff p606_u256k still violates
#: rule (c) AND its median class-none non-THP Rss is at least 50% of the base
#: median (>= 281072 KiB). Justification: the rule-(c) pass ceiling (65536)
#: and the refutation floor (281072) are separated ~4.3x; the gap between them
#: is the descriptive intermediate zone (reported descriptively, NO post-hoc
#: thresholds — design SS8(d)).
REFUTED_MARGIN_REL = 0.50

#: Base arm (sefer_stack_b) class-none non-THP Rss median in KiB, taken from
#: the P604 cross-table medians (docs/perf/P604_DENSE_THP_VMA_DETAIL_RESULTS.md,
#: class-none non-THP median ~562144 KiB on thp arms; repeat spread
#: 554216-613248 KiB). Frozen before slot-2 data.
BASE_NONE_MEDIAN_KIB = 562144

#: Derived absolute band edges (computed, not hand-set):
#:   upper = 562144 * 1.10 = 618358.4 KiB
#:   lower = 562144 * 0.90 = 505929.6 KiB  (~7.7x above the 65536 pass ceiling)
#: Derived refutation floor: 562144 * 0.50 = 281072 KiB.
P256K_BAND_ABS_FRACTION = int(round(P256K_BAND_REL * BASE_NONE_MEDIAN_KIB))  # = 56214
REFUTED_FLOOR_KIB = int(REFUTED_MARGIN_REL * BASE_NONE_MEDIAN_KIB)  # = 281072

# Slot-2 arm list and repetition count (design SS7.2; matches p606_slot2.yml).
SLOT2_ARMS = ["sefer_stack_b", "p606_u256k", "p606_p256k", "mi"]
REPETITIONS = 5


def journal_order():
    """Return the fixed launch order: list of (arm, rep), rep 1..REPETITIONS.

    Cyclic rotation by (rep-1) of the arms in SLOT2_ARMS order — the same
    pattern as the P604 slot journal (first REPETITIONS rows of the cyclic
    Latin square):
        rep1: sefer_stack_b p606_u256k p606_p256k mi
        rep2: p606_u256k     p606_p256k mi sefer_stack_b
        rep3: p606_p256k     mi sefer_stack_b p606_u256k
        rep4: mi             sefer_stack_b p606_u256k p606_p256k
        rep5: sefer_stack_b  p606_u256k p606_p256k mi
    Pure; no I/O.
    """
    n = len(SLOT2_ARMS)
    return [
        (SLOT2_ARMS[(i + rep - 1) % n], rep)
        for rep in range(1, REPETITIONS + 1)
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Rule (c) — "residual disappeared" for an arm
# ---------------------------------------------------------------------------

def classify_none(median_kib, share):
    """Rule (c): "residual disappeared" for an arm.

    Returns "pass" iff BOTH: median class-none non-THP Rss <= NONE_MED_MAX_KIB
    AND class-none share of non-THP Rss <= NONE_SHARE_MAX. Otherwise "fail".
    Pure; no I/O.
    """
    if median_kib <= NONE_MED_MAX_KIB and share <= NONE_SHARE_MAX:
        return "pass"
    return "fail"


# ---------------------------------------------------------------------------
# Rule (d) — p256k geometry band ("stays ~unchanged")
# ---------------------------------------------------------------------------

def classify_p256k(p256k_median_kib, p256k_min_kib, p256k_max_kib,
                   base_median_kib, base_min_kib, base_max_kib):
    """Rule (d): is p606_p256k inside its prediction band?

    "in_band" iff BOTH:
      1. p256k median is within +/-P256K_BAND_REL of the base median
         (a tiny float epsilon keeps the exact +/-10% edges inside the band),
         AND
      2. the per-repeat min-max ranges of class-none for p256k and base
         OVERLAP (overlap includes shared endpoints).
    Otherwise "out_of_band" => outcome 5 (geometry model wrong). Pure; no I/O.
    """
    if abs(p256k_median_kib - base_median_kib) > P256K_BAND_REL * base_median_kib * (1 + 1e-12):
        return "out_of_band"
    if p256k_max_kib < base_min_kib or base_max_kib < p256k_min_kib:
        return "out_of_band"
    return "in_band"


# ---------------------------------------------------------------------------
# Rule (d) — H1 verdict with outcome-5 priority
# ---------------------------------------------------------------------------

def h1_verdict(u256k_median_kib, u256k_share, u256k_pass, p256k_class):
    """H1 verdict for slot 2 (design SS8(d), SS9 outcome 5).

    OUTCOME_5_GEOMETRY_WRONG takes priority whenever p256k_class is
    "out_of_band" — no H1 verdict is written while the negative control
    contradicts its own design premise.

    Otherwise:
      H1_CONFIRMED   iff u256k_pass (rule (c) pass: full coverage erased the
                     flag-less class) and p256k is in_band (geometry
                     consistent with the model).
      H1_REFUTED     iff u256k fails rule (c) AND its median class-none is
                     >= REFUTED_MARGIN_REL of the base median (>= 281072 KiB).
      INTERMEDIATE   otherwise: partial shrink reported descriptively; no
                     post-hoc threshold is introduced.
    Pure; no I/O.
    """
    if p256k_class == "out_of_band":
        return "OUTCOME_5_GEOMETRY_WRONG"
    if u256k_pass:
        return "H1_CONFIRMED"
    if u256k_median_kib >= REFUTED_MARGIN_REL * BASE_NONE_MEDIAN_KIB \
            and u256k_share > NONE_SHARE_MAX:
        return "H1_REFUTED"
    return "INTERMEDIATE"


# ---------------------------------------------------------------------------
# Selftest (fail-closed)
# ---------------------------------------------------------------------------

def _selftest():
    failures = []

    def check(name, cond):
        if not cond:
            failures.append(name)
        print(("PASS" if cond else "FAIL") + " " + name)

    # --- exact frozen constant values ---
    print("== frozen constants ==")
    check("NONE_MED_MAX_KIB == 65536", NONE_MED_MAX_KIB == 65536)
    check("NONE_SHARE_MAX == 0.10", NONE_SHARE_MAX == 0.10)
    check("P256K_BAND_REL == 0.10", P256K_BAND_REL == 0.10)
    check("REFUTED_MARGIN_REL == 0.50", REFUTED_MARGIN_REL == 0.50)
    check("BASE_NONE_MEDIAN_KIB == 562144", BASE_NONE_MEDIAN_KIB == 562144)
    check("P256K_BAND_ABS_FRACTION == 56214", P256K_BAND_ABS_FRACTION == 56214)
    check("REFUTED_FLOOR_KIB == 281072", REFUTED_FLOOR_KIB == 281072)
    check("SLOT2_ARMS", SLOT2_ARMS == ["sefer_stack_b", "p606_u256k",
                                       "p606_p256k", "mi"])
    check("REPETITIONS == 5", REPETITIONS == 5)
    check("journal_order length == 20", len(journal_order()) == 20)
    expected_first = [("sefer_stack_b", 1), ("p606_u256k", 1),
                      ("p606_p256k", 1), ("mi", 1)]
    check("journal_order rep1 rotation", journal_order()[:4] == expected_first)
    expected_rep2 = [("p606_u256k", 2), ("p606_p256k", 2), ("mi", 2),
                     ("sefer_stack_b", 2)]
    check("journal_order rep2 rotation", journal_order()[4:8] == expected_rep2)

    # --- rule (c) boundary behavior exactly AT the thresholds ---
    print("== rule (c) boundaries ==")
    check("median 65536 & share 0.0 -> pass",
          classify_none(65536, 0.0) == "pass")
    check("median 65537 & share 0.0 -> fail",
          classify_none(65537, 0.0) == "fail")
    check("median 65536 & share exactly 0.10 -> pass",
          classify_none(65536, 0.10) == "pass")
    check("median 65536 & share 0.1001 -> fail",
          classify_none(65536, 0.1001) == "fail")

    # --- rule (d) p256k band edges exactly at +/-10% ---
    print("== rule (d) p256k band edges ==")
    base_med, bmin, bmax = 562144, 554216, 613248
    lo = 0.90 * base_med   # 505929.6 — exact lower edge
    hi = 1.10 * base_med   # 618358.4 — exact upper edge
    check("p256k median exactly at -10% edge -> in_band",
          classify_p256k(lo, bmin, bmax, base_med, bmin, bmax)
          == "in_band")
    check("p256k median exactly at +10% edge -> in_band",
          classify_p256k(hi, bmin, bmax, base_med, bmin, bmax)
          == "in_band")
    check("p256k median just below -10% edge -> out_of_band",
          classify_p256k(lo - 0.01, bmin, bmax, base_med, bmin, bmax)
          == "out_of_band")
    check("p256k median just above +10% edge -> out_of_band",
          classify_p256k(hi + 0.01, bmin, bmax, base_med, bmin, bmax)
          == "out_of_band")
    check("disjoint rep ranges -> out_of_band",
          classify_p256k(base_med, base_med + 100000, base_med + 200000,
                         base_med, bmin, bmax) == "out_of_band")
    check("ranges sharing an endpoint overlap -> in_band",
          classify_p256k(base_med, bmax, base_med + 5000,
                         base_med, bmin, bmax) == "in_band")

    # --- H1 verdict logic ---
    print("== H1 verdict ==")
    check("outcome 5 priority over H1 confirm",
          h1_verdict(1000, 0.01, True, "out_of_band")
          == "OUTCOME_5_GEOMETRY_WRONG")
    check("H1 confirmed (u256k pass + p256k in band)",
          h1_verdict(1000, 0.01, True, "in_band") == "H1_CONFIRMED")
    check("H1 refuted at exactly 50% margin (281072)",
          h1_verdict(281072, 1.0, False, "in_band") == "H1_REFUTED")
    check("just below refuted margin -> INTERMEDIATE",
          h1_verdict(281071.99, 1.0, False, "in_band") == "INTERMEDIATE")
    check("fails (c) but small residual -> INTERMEDIATE",
          h1_verdict(100000, 0.5, False, "in_band") == "INTERMEDIATE")

    # --- design SS14 synthetic controls (NOT data) ---
    print("== synthetic controls, not data ==")
    # Pass control: full coverage predicts near-0 residual.
    v = classify_none(32768, 0.05)
    print("pass control (none ~32768 KiB at 5 pct share): {} — synthetic control, not data".format(v))
    check("pass control -> pass", v == "pass")
    # Fail control: residual persists at the base-like level.
    v = classify_none(542568, 1.00)
    print("fail control (none ~542568 KiB at 100 pct share): {} — synthetic control, not data".format(v))
    check("fail control -> fail", v == "fail")
    print("synthetic controls are labeled 'synthetic control, not data' and are never reported as data (design SS14).")

    print("== %d failure(s) ==" % len(failures))
    for f in failures:
        print("FAILED: " + f)
    return 1 if failures else 0


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(_selftest())
    print(__doc__)
    sys.exit(2)
