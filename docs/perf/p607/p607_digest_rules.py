#!/usr/bin/env python3
"""P607 slot FROZEN preregistered decision rules (design
docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md §8, registered BEFORE
any P607 data). Imported by p607_slot_tools.py and p607_fixture.py; the
constants and verdict functions here are FINAL — they must not change after
this point without a new preregistration.

P607 = ONE slot re-using the P606 slot-1 machinery unchanged except arm
lists (design §9). The P606 slot-1 rule definitions are the FROZEN baseline
(§8(a): "Time — P606 slot-1 definitions verbatim"): parity iff the upper
bound of the paired 95% CI of the arm/`mi` ratio <= 1.10 on `large_dense`;
dense-win iff upper <= 0.95; guards "price, remains flag" if the guard
upper vs `sefer` > 1.00; `sefer_control` window [0.98, 1.02]. Memory
violation (§8(b)): median peak-RSS ratio > 1.10 AND delta > 64 MiB — BOTH
conditions, bytes exact, MiB display only.

Therefore the threshold constants and the control/parity/win/guard/memory
rule functions are REUSED FROM p606_digest_rules BY IMPORT (single
implementation, zero duplication). This file overrides ONLY what P607
preregisters differently:

- ARMS (design §1.3/§7): base judges `sefer`, `sefer_control`, `p606_u256k`
  (RE-RUN in the same slot), `mi`, plus six new u256k-delta arms. NOTE: the
  P606 arm list included `sefer_stack_b`; the P607 design's base judge list
  does NOT — 10 arms.
- time_decision (§8(d) outcome table, P607 wording): winner / user flag /
  partial / HA-refuted, with the "no effect" outcome decided mechanically
  against the re-run `p606_u256k` parity interval.
"""
from __future__ import annotations
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(PERF, "p606")]

# Frozen P606 slot-1 thresholds and rule functions, REUSED VERBATIM (design
# §8(a): P606 definitions verbatim; §8(b) memory rule identical).
from p606_digest_rules import (  # noqa: E402,F401
    BASE_ARM,
    CONTROL_ARM,
    CONTROL_WINDOW,
    GUARD_UPPER_MAX,
    MIB,
    MEM_DELTA_MAX_BYTES,
    MEM_RATIO_MAX,
    PARITY_UPPER_MAX,
    REFERENCE_ARM,
    WIN_UPPER_MAX,
    control_ok,
    dense_win_pass,
    guard_verdict,
    memory_breach,
    memory_verdict_line,
    parity_pass,
    reachability_report,
)

# Slot arm list, EXACTLY design §7: 4 base judges + 6 new arms, in the
# preregistered order. `sefer_stack_b` is NOT in the P607 design's base
# judge list (design §1.3); the machinery's hard control anchor
# (`sefer_control`) IS included — the P606 design-gap note carries forward.
ARMS = ("sefer", "sefer_control", "p606_u256k", "mi",
        "p607_b1g", "p607_b512m", "p607_b256m",
        "p607_h512m", "p607_thp_cap", "p607_b1g_cap")
TREATMENT_ARMS = tuple(a for a in ARMS if a not in
                       {BASE_ARM, CONTROL_ARM, REFERENCE_ARM})
# The re-run P606 winner: the §8(d) "no effect" reference interval.
RERUN_ARM = "p606_u256k"
NEW_ARMS = ("p607_b1g", "p607_b512m", "p607_b256m",
            "p607_h512m", "p607_thp_cap", "p607_b1g_cap")

# Design §7 knob map (frozen; the delta each new arm applies on the u256k
# base). Preregistered for the README/tools activation summary; the judge
# verifies the resolved config in-process (thp::config_json / thp_die,
# exit 2, BEFORE any record is written).
ARM_KNOBS = {
    "p607_b1g": {"budget_bytes": 1 << 30, "headroom_bytes": 2 << 30,
                 "huge_page_budget_bytes": 0},
    "p607_b512m": {"budget_bytes": 512 << 20, "headroom_bytes": 2 << 30,
                   "huge_page_budget_bytes": 0},
    "p607_b256m": {"budget_bytes": 256 << 20, "headroom_bytes": 2 << 30,
                   "huge_page_budget_bytes": 0},
    "p607_h512m": {"budget_bytes": 2 << 30, "headroom_bytes": 512 << 20,
                   "huge_page_budget_bytes": 0},
    "p607_thp_cap": {"budget_bytes": 2 << 30, "headroom_bytes": 2 << 30,
                     "huge_page_budget_bytes": 1 << 30},
    "p607_b1g_cap": {"budget_bytes": 1 << 30, "headroom_bytes": 2 << 30,
                     "huge_page_budget_bytes": 1 << 30},
}


def time_decision(arm, parity_ci_hi, win_ci_hi, mem_breach, timing_trusted,
                  rerun_parity_lo=None, rerun_parity_hi=None):
    """§8(d) outcome table, frozen P607 wording. The "no effect" outcome
    (4) is decided MECHANICALLY: the arm's parity upper must sit INSIDE the
    re-run `p606_u256k` parity 95% interval [lo, hi] (both bounds supplied
    by the caller from the SAME slot's paired stats — never archived
    numbers). Missing rerun bounds -> outcome 4 is not claimable."""
    if not timing_trusted:
        return ("UNKNOWN (control anchor outside [0.98, 1.02]; estimates "
                "printed, no verdict; §8(a): re-dispatch up to two "
                "additional repeats, then report UNKNOWN and let the "
                "memory rule decide)")
    if parity_pass(parity_ci_hi) and not mem_breach:
        return ("OUTCOME 1: PARITY without memory price -> winner; "
                "second-host replicate before any default discussion")
    if parity_pass(parity_ci_hi) and mem_breach:
        return ("OUTCOME 2: PARITY with guard price -> user flag named "
                "and README-documented, NO default change (owner rule "
                "2026-12-16; the guard price goes verbatim into the flag "
                "description and never blocks the large_dense winner "
                "decision)")
    if dense_win_pass(win_ci_hi):
        return ("OUTCOME 3: improvement (upper <= 0.95 vs sefer) without "
                "parity -> partial: next lever / kernel_ms analysis; if "
                "kernel_ms still dominates, the gap is not cache-addressable "
                "— escalate to a fault-path diagnostic")
    in_u256k_band = (arm != RERUN_ARM and rerun_parity_lo is not None
                     and rerun_parity_lo <= parity_ci_hi <= rerun_parity_hi)
    if arm == RERUN_ARM:
        return ("OUTCOME u256k: re-run baseline arm (reference interval "
                "for outcome 4); its own row is informational, decided by "
                "the same table only for completeness")
    if in_u256k_band:
        return ("OUTCOME 4: no effect (~= u256k baseline within CI) -> "
                "HA refuted; HB/HC status decided by arms p607_b256m and "
                "p607_thp_cap respectively; if both also inert, the "
                "residual gap needs a new diagnostic, not another cache arm")
    return ("no parity and no >=5% win vs base on this arm (time part); "
            "outside the re-run u256k interval -> the knob moved time")
