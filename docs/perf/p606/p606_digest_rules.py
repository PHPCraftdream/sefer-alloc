#!/usr/bin/env python3
"""P606 slot-1 FROZEN preregistered decision rules (design
docs/perf/P606_COVERAGE_LEVER_ARMS_DESIGN.md §8/§9, registered BEFORE any
P606 data). Imported by p606_s1_digest.py and p606_s1_tools.py; the
constants and verdict functions here are FINAL — they must not change
after this point without a new preregistration.

P606 slot 1 = the P601-machinery judge slot (§7.1): paired 95% CI vs `mi`,
n=20 clean reps, ABBA discipline, memory digest per P601 rules, P601 guard
scenarios. Rules implemented here, P601 definitions verbatim:

- (a) Time parity: the UPPER 95% CI of the paired arm/`mi` ratio <= 1.10 on
  `large_dense` (P601: "dense parity vs mi upper <= 1.10"). Improvement vs
  base: dense-win iff upper <= 0.95 (P601: ">=5% win vs sefer upper <=
  0.95"). Guards: upper vs `sefer` <= 1.00 on non-dense scenarios, else
  exactly "price, remains flag"; control window [0.98, 1.02] else the
  affected scenario's timing verdicts are UNKNOWN.
- (b) Memory breach: median peak-RSS ratio > 1.10 AND delta > 64 MiB —
  BOTH parts must hold (P601: "both parts must hold; bytes compared
  exactly, MiB display only"). One failing part means NO breach.

The mechanism rule (c) and the H1 rule (d) belong to slot 2 (P604
machinery) and are NOT computed here.
"""
from __future__ import annotations

# Slot-1 arm list. Design §7.1 lists seven arms WITHOUT sefer_control, but
# the P601 machinery this slot reuses hardcodes a sefer_control anchor
# (p601_slot.yml journal --arms; control windows in the reducer and digest),
# so the control IS included — a confirmed design gap, reported in the slot
# package headers. Order is the preregistered launch order.
ARMS = ("sefer", "sefer_control", "sefer_stack_b", "mi",
        "p606_u2", "p606_u1m", "p606_u256k", "p606_p256k")
BASE_ARM = "sefer"
REFERENCE_ARM = "mi"
CONTROL_ARM = "sefer_control"
NEGATIVE_CONTROL_ARM = "p606_p256k"
MAX_COVERAGE_ARM = "p606_u256k"
TREATMENT_ARMS = tuple(a for a in ARMS if a not in
                       {BASE_ARM, CONTROL_ARM, REFERENCE_ARM})

# --- (a) time thresholds (P601 wording, frozen) ---
PARITY_UPPER_MAX = 1.10
WIN_UPPER_MAX = 0.95
GUARD_UPPER_MAX = 1.00
CONTROL_WINDOW = (0.98, 1.02)

# --- (b) memory thresholds (P601 wording, frozen; bytes exact) ---
MEM_RATIO_MAX = 1.10
MEM_DELTA_MAX_BYTES = 64 * 1024 * 1024
MIB = 1048576


def control_ok(ci_lo, ci_hi):
    """P601 control anchor: sefer_control/sefer CI inside [0.98, 1.02]."""
    return ci_lo >= CONTROL_WINDOW[0] and ci_hi <= CONTROL_WINDOW[1]


def parity_pass(ci_hi):
    """Rule (a) parity: paired arm/mi 95% CI upper <= 1.10."""
    return ci_hi <= PARITY_UPPER_MAX


def dense_win_pass(ci_hi):
    """Rule (a) improvement vs base: paired arm/sefer 95% CI upper <= 0.95."""
    return ci_hi <= WIN_UPPER_MAX


def guard_verdict(ci_hi, timing_trusted):
    """Rule (a) guard: upper vs sefer <= 1.00 else 'price, remains flag';
    a broken control anchor makes the verdict exactly UNKNOWN."""
    if not timing_trusted:
        return "UNKNOWN"
    return "within guard" if ci_hi <= GUARD_UPPER_MAX else "price, remains flag"


def memory_breach(median_arm_bytes, median_ref_bytes):
    """Rule (b): breach iff median peak-RSS ratio > 1.10 AND delta > 64 MiB.
    BOTH parts must hold; bytes compared exactly, MiB display only. Returns
    (breach, ratio, delta_bytes)."""
    ratio = median_arm_bytes / median_ref_bytes
    delta = median_arm_bytes - median_ref_bytes
    breach = ratio > MEM_RATIO_MAX and delta > MEM_DELTA_MAX_BYTES
    return breach, ratio, delta


def memory_verdict_line(arm, median_arm, median_ref):
    breach, ratio, delta = memory_breach(median_arm, median_ref)
    return (f"memory {arm}/mi median peak_rss: ratio={ratio:.6f}, "
            f"delta_bytes={delta}, breach={breach}")


def time_decision(arm, parity_ci_hi, win_ci_hi, mem_breach, timing_trusted):
    """Slot-1 time-part decision string per the design §9 outcomes table.
    Outcomes 1-3 verbatim next steps; outcomes 4/5 TIME-PART decision
    strings only — the mechanism question (§8 rule c) and H1 (rule d) are
    slot 2 and are never decided here."""
    if not timing_trusted:
        return ("UNKNOWN (control anchor outside [0.98, 1.02]; estimates "
                "printed, no verdict)")
    if parity_pass(parity_ci_hi) and not mem_breach:
        return ("OUTCOME 1: PARITY reached without memory breach -> promote "
                "the arm's lever combination to a user-facing documented "
                "flag; re-run replicate on a second host before any default "
                "change")
    if parity_pass(parity_ci_hi) and mem_breach:
        return ("OUTCOME 2: parity reached WITH memory breach -> user flag "
                "ONLY (owner rule 2026-12-16; opt-in, NOT default — P316 "
                "lesson)")
    if dense_win_pass(win_ci_hi):
        return ("OUTCOME 3: time improves vs base (upper <= 0.95) but no "
                "parity -> combine the winning coverage arm with the "
                "remaining P601 stack deltas; rerun in a new preregistered "
                "slot")
    if arm == MAX_COVERAGE_ARM:
        return ("OUTCOME 4 time-part candidate: no time effect vs base "
                "(u256k ~= base) -> H1/mechanism decided at slot 2; if rule "
                "(c) also fails there, next diagnostic = advice telemetry "
                "(P605 §3)")
    if arm == NEGATIVE_CONTROL_ARM:
        return ("OUTCOME 5 time-part candidate: negative control moved — "
                "compare against the base arm's verdicts; any contrary "
                "movement stops all measurement, re-read the code (extent "
                "selection, geometry, below-min path) before any further "
                "slot")
    return ("no parity and no >=5% win vs base on this arm (time part); "
            "mechanism pending slot 2")


def reachability_report():
    """Threshold reachability, proven on synthetic control inputs (synthetic
    control, not data): the parity/win/guard/memory thresholds must each be
    reachable on BOTH sides with values far from the boundary (P603 lesson:
    not near-edge). Returns (name, ok) tuples asserted by the selftests."""
    wide = [(PARITY_UPPER_MAX, 0.90, True), (PARITY_UPPER_MAX, 1.60, False),
            (WIN_UPPER_MAX, 0.80, True), (WIN_UPPER_MAX, 1.20, False),
            (GUARD_UPPER_MAX, 0.95, True), (GUARD_UPPER_MAX, 1.15, False)]
    out = []
    for thr, hi, want in wide:
        name = f"upper {hi} vs threshold {thr} -> {'pass' if want else 'fail'}"
        got = hi <= thr
        out.append((name, got == want))
    base, ref = 800 * MIB, 700 * MIB
    breach_both, _, _ = memory_breach(base, ref)               # 1.143 and +100 MiB
    out.append(("memory both parts (ratio 1.143, +100 MiB) -> breach",
                breach_both is True))
    ratio_only, _, _ = memory_breach(300 * MIB + 63 * MIB, 300 * MIB)  # ratio 1.21, delta 63 MiB
    out.append(("memory ratio-only (ratio 1.21, delta 63 MiB) -> NO breach",
                ratio_only is False))
    delta_only, _, _ = memory_breach(1000 * MIB + 70 * MIB, 1000 * MIB)  # ratio 1.07, delta 70 MiB
    out.append(("memory delta-only (ratio 1.07, delta 70 MiB) -> NO breach",
                delta_only is False))
    exact_edge, _, _ = memory_breach(ref + MEM_DELTA_MAX_BYTES, ref)
    out.append(("memory exact +64 MiB at ratio <= 1.10 -> NO breach (strict >)",
                exact_edge is False))
    return out
