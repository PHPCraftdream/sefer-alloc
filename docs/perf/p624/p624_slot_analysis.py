#!/usr/bin/env python3
"""P624 slot analysis (task #547): statistics, class-aware D evaluation, reducers.

Design: docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md
(Revision 2; parent card 165). Standard library only; no cargo, no
measurements, no network. Run with `python -B -I -X utf8`.

Adapted from docs/perf/p617/p617_slot_tools.py with P624 constants from
p624_slot_core (R = 1024 chains for Job R; frozen thresholds unchanged) and
class-aware D evaluation (D(ii) is a trigger ONLY in class EPYC 9V74;
D(i)/(iii)/(iv) are active in EVERY class).
"""

from __future__ import annotations

import math
import statistics
import sys
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from p624_slot_core import (  # noqa: E402
    ADEQUACY_MAX_CI_WIDTH,
    ARMS,
    BASE_SCENARIO,
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    CONTROL_WINDOW,
    COUNTER_KEYS,
    EXPECTED_RATIO_PAIRS,
    GAP_UPPER,
    JOB_BUDGET,
    JOB_MODE,
    JOB_OPS,
    JOB_REPEAT,
    KERNEL_SHARE_HALF,
    KNOB_ARMS,
    N_MIN,
    P609_REFERENCE,
    P609_WARM_CLASS,
    REPS,
    REPEAT_CHAINS,
    SCENARIO_R,
    SCENARIO_W,
    SCHEMA,
    SCHEMA_VERSION,
    SEFER_ARMS,
    TICK_MS,
    TICK_NS,
    TIMING_SCENARIOS,
    WIN_UPPER,
    _is_int,
    fail,
    n_large_steps,
    n_steps,
    normalize_class,
    ratio_ci,
    tcrit_975,
    validate_records,
)


# ---------------------------------------------------------------- statistics
def _median_fraction(values):
    vals = sorted(Fraction(v) for v in values)
    n = len(vals)
    if n % 2 == 1:
        return vals[n // 2]
    return (vals[n // 2 - 1] + vals[n // 2]) / 2


class _SplitMix64:
    MASK = (1 << 64) - 1

    def __init__(self, seed):
        self.state = seed & self.MASK

    def next(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & self.MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self.MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self.MASK
        return z ^ (z >> 31)

    def below(self, n):
        return self.next() % n


def _quantile(sorted_vals, q):
    n = len(sorted_vals)
    if n == 0:
        fail("quantile of empty list")
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def _stime_ticks(rec, label):
    km = rec["kernel_ms"]
    if not _is_int(km) or km < 0 or km % TICK_MS != 0:
        fail(f"{label}: kernel_ms must be a multiple of {TICK_MS}")
    return km // TICK_MS


def split_share_pairs(by, reps):
    pairs = []
    for rep in range(1, reps + 1):
        h = by[(rep, "sefer_hpbmin1")]
        m = by[(rep, "mi")]
        wt = h["wall_ns"] - m["wall_ns"]
        kt = _stime_ticks(h, f"rep={rep} sefer_hpbmin1") - _stime_ticks(m, f"rep={rep} mi")
        pairs.append((wt, kt))
    return pairs


def split_share_ci(pairs):
    """S = TICK_NS * sum(d_stime_ticks) / sum(d_wall_ns) with deterministic
    paired bootstrap (BOOTSTRAP_RESAMPLES draws, seed BOOTSTRAP_SEED)."""
    total_wt = sum(wt for wt, _ in pairs)
    total_kt = sum(kt for _, kt in pairs)
    if total_wt <= 0:
        return None, None, None, False, "nonpositive wall-residual sum"
    point = TICK_NS * total_kt / total_wt
    rng = _SplitMix64(BOOTSTRAP_SEED)
    n = len(pairs)
    vals = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sw = 0
        sk = 0
        for _ in range(n):
            wt, kt = pairs[rng.below(n)]
            sw += wt
            sk += kt
        if sw <= 0:
            return point, None, None, False, "degenerate bootstrap resample"
        vals.append(TICK_NS * sk / sw)
    vals.sort()
    return point, _quantile(vals, 0.025), _quantile(vals, 0.975), True, ""


def control_anchor(by, reps):
    point, lo, hi = ratio_ci(by, reps, "sefer_control", "sefer", tcrit_975(reps - 1))
    ok = lo >= CONTROL_WINDOW[0] and hi <= CONTROL_WINDOW[1]
    return point, lo, hi, ok


def adequacy_gate(by_r, reps, split):
    point, lo, hi, ok, why = split
    wall_medians = {
        arm: statistics.median(by_r[(rep, arm)]["wall_ns"] for rep in range(1, reps + 1))
        for arm in ARMS
    }
    min_wall = min(wall_medians.values())
    wall_ok = min_wall >= 100_000_000
    width = (hi - lo) if (ok and hi is not None) else None
    width_ok = width is not None and width <= ADEQUACY_MAX_CI_WIDTH
    return wall_ok, width_ok, wall_medians, width, why


def regime_shape_gate(by_w, by_r, reps):
    counters = (
        "realloc_inplace",
        "realloc_move_dest_large_realloc_move",
        "realloc_move_dest_small",
    )
    for arm in SEFER_ARMS:
        for key in counters:
            w_vals = [by_w[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
            r_vals = [by_r[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
            w_med = _median_fraction(w_vals)
            r_med = _median_fraction(r_vals) / REPEAT_CHAINS
            if w_med != r_med:
                return False, f"{arm}.{key}: run R per-chain median {r_med} != run W median {w_med}"
    return True, ""


# ------------------------------------------------- class-aware D evaluation
def d_evaluation(by_w, reps, class_key):
    """Evaluate the four Job W D triggers with Revision 2 class scope.

    D(i), D(iii), D(iv) are active in EVERY class. D(ii) is a trigger ONLY
    in class AMD EPYC 9V74 80-Core Processor (the P609 archived reference
    class); on every other class D(ii) is DESCRIPTIVE-ONLY and never fires.
    """
    tcrit = tcrit_975(reps - 1)
    _, _, hs_hi = ratio_ci(by_w, reps, "sefer_hpbmin1", "sefer", tcrit)
    _, _, hm_hi = ratio_ci(by_w, reps, "sefer_hpbmin1", "mi", tcrit)
    _, _, sm_hi = ratio_ci(by_w, reps, "sefer", "mi", tcrit)
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by_w, reps)
    is_9v74 = class_key == P609_WARM_CLASS

    d_i = hs_hi > WIN_UPPER
    d_ii_observed = hm_hi <= GAP_UPPER
    d_ii_active = d_ii_observed if is_9v74 else False
    d_iii = sm_hi <= GAP_UPPER
    d_iv = not ctrl_ok
    flags = (d_i, d_ii_active, d_iii, d_iv)

    if d_i:
        status_i = f"FIRES (upper {hs_hi:.4f} > {WIN_UPPER:.2f})"
    else:
        status_i = f"no (upper {hs_hi:.4f} <= {WIN_UPPER:.2f})"
    if is_9v74:
        if d_ii_active:
            status_ii = (
                f"FIRES (same-class EPYC 9V74 reference; upper {hm_hi:.4f} <= {GAP_UPPER:.2f})"
            )
        else:
            status_ii = (
                f"no (same-class EPYC 9V74 reference; upper {hm_hi:.4f} > {GAP_UPPER:.2f})"
            )
    else:
        observed_text = "yes" if d_ii_observed else "no"
        cmp_text = "<=" if d_ii_observed else ">"
        status_ii = (
            f"descriptive-only (not a trigger on class {class_key}; active only in "
            f"{P609_WARM_CLASS}); observed: {observed_text} "
            f"(upper {hm_hi:.4f} {cmp_text} {GAP_UPPER:.2f})"
        )
    if d_iii:
        status_iii = f"FIRES (upper {sm_hi:.4f} <= {GAP_UPPER:.2f})"
    else:
        status_iii = f"no (upper {sm_hi:.4f} > {GAP_UPPER:.2f})"
    if d_iv:
        status_iv = (
            f"FIRES (anchor {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] outside "
            f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}])"
        )
    else:
        status_iv = (
            f"no (anchor {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] inside "
            f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}])"
        )

    labels = {
        f"(i) sefer_hpbmin1/sefer upper > {WIN_UPPER:.2f}": status_i,
        f"(ii) sefer_hpbmin1/mi upper <= {GAP_UPPER:.2f}": status_ii,
        f"(iii) sefer/mi upper <= {GAP_UPPER:.2f}": status_iii,
        f"(iv) Job W control anchor sefer_control/sefer outside "
        f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]": status_iv,
    }
    values = {
        "hs_hi": hs_hi,
        "hm_hi": hm_hi,
        "sm_hi": sm_hi,
        "ctrl_point": ctrl_point,
        "ctrl_lo": ctrl_lo,
        "ctrl_hi": ctrl_hi,
        "ctrl_ok": ctrl_ok,
    }
    return {
        "is_9v74": is_9v74,
        "flags": flags,
        "d_ii_observed": d_ii_observed,
        "labels": labels,
        "values": values,
    }


def d_triggers(by, reps, class_key):
    """Compatibility wrapper: returns (labels_dict, values)."""
    evaluation = d_evaluation(by, reps, class_key)
    return evaluation["labels"], evaluation["values"]


# -------------------------------------------------------------- reduce output
def _median_field(by, reps, arm, field):
    vals = [by[(rep, arm)][field] for rep in range(1, reps + 1)]
    if any(v is None for v in vals):
        return None
    return statistics.median(vals)


def _oracle_summary(by, scenario, reps):
    n = reps * len(ARMS)
    sefer_n = reps * len(SEFER_ARMS)
    knob_n = reps * len(KNOB_ARMS)
    budget = JOB_BUDGET[scenario]
    repeat = JOB_REPEAT[scenario]
    lines = [
        f"- grid: {n} records = {reps} paired reps x {len(ARMS)} arms; per-rep seed == rep*7+3; "
        "fresh process per (rep, arm); same-rep ops/checksum pairing",
        f"- O1 config (R26-4): requested == resolved == process tuple and zero conflict deltas in "
        f"{sefer_n}/{sefer_n} Sefer records; window.cache_budget_bytes == {budget} in "
        f"{sefer_n}/{sefer_n} Sefer records, null in {reps}/{reps} mi records",
        f"- O2 activation: knob arms ({', '.join(KNOB_ARMS)}) fresh-advice == {repeat} per record in "
        f"{knob_n}/{knob_n} records; plain arms recorded (no asserted value)",
        f"- O3 census (derived from chain_sizes): realloc_calls == {n_steps(scenario)}; "
        f"inplace + move_dest_large_realloc_move == {n_large_steps(scenario)} in "
        f"{sefer_n}/{sefer_n} Sefer records",
        f"- O4 v2 fields: schema {SCHEMA!r} v{SCHEMA_VERSION}, window.mode={JOB_MODE[scenario]!r}, "
        f"repeat_chains={repeat}, faults/user_ms/kernel_ms/tick_ms=10/CPU ns verified in {n}/{n} records",
    ]
    return lines


def _ratio_table(by, reps):
    tcrit = tcrit_975(reps - 1)
    lines = [
        "| ratio | role | point [95% interval] |",
        "|---|---|---:|",
    ]
    table = {}
    for num, den, role in EXPECTED_RATIO_PAIRS:
        point, lo, hi = ratio_ci(by, reps, num, den, tcrit)
        table[f"{num}/{den}"] = (point, lo, hi)
        lines.append(f"| {num}/{den} | {role} | {point:.4f} [{lo:.4f}; {hi:.4f}] |")
    return lines, table


def _fault_cpu_table(by, reps, scenario):
    repeat = JOB_REPEAT[scenario]
    per_chain = scenario == SCENARIO_R
    unit = f"per chain (total/{repeat})" if per_chain else "per rep"
    lines = [
        f"| arm | median faults_minor ({unit}) | median faults_major | median user_ms | "
        "median kernel_ms | median thread_cpu_ns | median process_cpu_ns | median anon_huge_pages_kib |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        def med(field):
            raw = _median_field(by, reps, arm, field)
            if raw is None:
                return "n/a"
            if per_chain and field in ("faults_minor", "faults_major"):
                return f"{raw / repeat:.1f}"
            if isinstance(raw, float):
                return f"{raw:.1f}"
            return f"{raw}"
        lines.append(
            f"| {arm} | {med('faults_minor')} | {med('faults_major')} | {med('user_ms')} | "
            f"{med('kernel_ms')} | {med('thread_cpu_ns')} | {med('process_cpu_ns')} | "
            f"{med('anon_huge_pages_kib')} |"
        )
    return lines


def _composition_table(by, reps, scenario):
    repeat = JOB_REPEAT[scenario]
    per_chain = scenario == SCENARIO_R
    unit = f"per chain (total/{repeat})" if per_chain else "per rep"
    lines = [
        f"| arm | median faults_minor ({unit}) | median fresh-advice attempts ({unit}) | "
        f"median inplace ({unit}) | median move_dest_large_realloc_move ({unit}) | "
        f"median move_dest_small ({unit}) |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def med_counter(arm, key):
        vals = [by[(rep, arm)]["realloc_counters"][key] for rep in range(1, reps + 1)]
        if any(v is None for v in vals):
            return "n/a"
        m = _median_fraction(vals)
        if per_chain:
            m = m / repeat
        return f"{float(m):.1f}"

    for arm in ARMS:
        faults = _median_field(by, reps, arm, "faults_minor")
        faults_s = "n/a" if faults is None else (
            f"{faults / repeat:.1f}" if per_chain else f"{faults:.1f}"
        )
        if arm == "mi":
            attempts_s = "null (no Sefer observer)"
        else:
            vals = [by[(rep, arm)]["path_oracle"]["observer_count"] for rep in range(1, reps + 1)]
            m = _median_fraction(vals)
            if per_chain:
                m = m / repeat
            attempts_s = f"{float(m):.1f}"
        lines.append(
            f"| {arm} | {faults_s} | {attempts_s} | "
            f"{med_counter(arm, 'realloc_inplace')} | "
            f"{med_counter(arm, 'realloc_move_dest_large_realloc_move')} | "
            f"{med_counter(arm, 'realloc_move_dest_small')} |"
        )
    return lines


def _job_section(by, reps, scenario, include_p609_ref=False, class_key=None):
    repeat = JOB_REPEAT[scenario]
    lines = [
        f"### Job {'W' if scenario == SCENARIO_W else 'R'} — scenario `{scenario}`",
        "",
        "Oracles (enforced fail-closed by validate):",
        *_oracle_summary(by, scenario, reps),
        "",
        "Paired time ratios (geometric mean of per-rep log ratios, Student-t 95% "
        f"interval, df = {reps - 1}):",
        "",
    ]
    ratio_lines, ratio_table = _ratio_table(by, reps)
    lines += ratio_lines
    if include_p609_ref:
        lines.append("")
        if class_key == P609_WARM_CLASS:
            lines.append(
                "P609 archived reference (same-class reference for class EPYC 9V74; "
                "needed ONLY by D(ii)):"
            )
        else:
            lines.append(
                "P609 archived reference (cross-class/descriptive-only: the P609 reference "
                f"was measured on {P609_WARM_CLASS} and is NOT used by D(i)/(iii)/(iv); "
                f"D(ii) descriptive-only on class {class_key}):"
            )
        for name, ref in P609_REFERENCE.items():
            point, lo, hi = ratio_table[name]
            lines.append(
                f"- {name}: in-run {point:.4f} [{lo:.4f}; {hi:.4f}] vs P609 "
                f"{ref[0]:.4f} [{ref[1]:.4f}; {ref[2]:.4f}]"
            )
    comp_unit = f"per chain (total/{repeat})" if scenario == SCENARIO_R else "per rep"
    lines += [
        "",
        f"Fault/CPU tables (mechanism evidence, NOT time evidence; {scenario}; "
        "user_ms/kernel_ms are 10 ms tick-quantized and used for the split ONLY in Job R; "
        "Job W values are reported as quantized and excluded):",
        "",
        *_fault_cpu_table(by, reps, scenario),
        "",
        f"Per-chain fault/advice composition ({comp_unit}):",
        "",
        *_composition_table(by, reps, scenario),
    ]
    return lines, ratio_table


def _require_class_key(class_key, where):
    if not isinstance(class_key, str) or not class_key.strip():
        fail(f"{where}: O5r CPU class undefined/unparsed: {class_key!r}")
    normalized = normalize_class(class_key)
    if normalized != class_key:
        fail(f"{where}: class_key {class_key!r} is not normalized (expected {normalized!r})")
    return class_key


def reduce_single(records, scenario, reps, class_key):
    _require_class_key(class_key, "reduce_single")
    validate_records(records, scenario, "timing", reps)
    by = {(r["rep"], r["arm"]): r for r in records}
    lines = [
        f"# P624 job summary: scenario `{scenario}` ({reps} paired reps x 5 arms)",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc` only. "
        "Ratios within this one job only; hosts and jobs are never pooled; "
        "classes are never mixed or pooled.",
        "",
        f"CPU class (O5r, normalized): `{class_key}`",
        f"n_min = {N_MIN} valid tasks per class (SS8(a): 1 primary dispatch + 2 repeats); "
        "this is a single task (< n_min) so no class letter is issued yet.",
        "",
    ]
    section, ratio_table = _job_section(
        by, reps, scenario, include_p609_ref=(scenario == SCENARIO_W), class_key=class_key
    )
    lines += section
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by, reps)
    lines += [
        "",
        f"Control anchor sefer_control/sefer: {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] "
        f"in [{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if ctrl_ok else 'FAIL'}",
    ]
    if not ctrl_ok:
        lines.append(
            "SS8(a): re-dispatch THIS SAME slot definition up to two additional repeats "
            "(same commit, same arm list, within the same class on this job side) before any "
            "verdict is written; repeats never replace the primary; if the control still "
            "fails, report insufficient data / D per the frozen priority."
        )
    if scenario == SCENARIO_W:
        d_eval = d_evaluation(by, reps, class_key)
        lines.append("")
        lines.append(
            f"Job W D trigger evaluation (class `{class_key}`; frozen; D is evaluated FIRST "
            "and suppresses X/Y/Z'):"
        )
        for name, status in d_eval["labels"].items():
            lines.append(f"- {name}: {status}")
        if class_key == P609_WARM_CLASS:
            lines.append(
                "P609 reference scope: class is AMD EPYC 9V74 80-Core Processor; the P609 "
                "archived reference is the same-class reference needed ONLY by D(ii)."
            )
        else:
            lines.append(
                "P609 reference scope: the P609 reference was measured on "
                f"{P609_WARM_CLASS} and is NOT used by D(i)/(iii)/(iv); "
                f"D(ii) descriptive-only on class {class_key}."
            )
        lines.append(
            "Job W D: "
            + ("FIRES — in-run contradiction with P609; no X/Y/Z' letter is issued; owner re-scopes."
               if any(d_eval["flags"])
               else "does not fire")
        )
        lines.append("Split S and X/Y/Z' require the Job R artifact (use `reduce --both`).")
        lines.append(
            f"Single task (< n_min={N_MIN}): insufficient for a class letter; no class letter is issued."
        )
    else:
        pairs = split_share_pairs(by, reps)
        split = split_share_ci(pairs)
        point, lo, hi, s_ok, s_why = split
        wall_ok, width_ok, wall_meds, width, _why = adequacy_gate(by, reps, split)
        _, _, hm_hi = ratio_table["sefer_hpbmin1/mi"]
        residual_ok = hm_hi > GAP_UPPER
        lines += [
            "",
            "Job R split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the paired reps "
            f"(`sefer_hpbmin1 - mi`), deterministic paired bootstrap {BOOTSTRAP_RESAMPLES} "
            f"resamples, splitmix64 seed {BOOTSTRAP_SEED}:",
            f"- split S point: {point:.4f}" if point is not None else f"- split S: not computable ({s_why})",
            f"- split S 95% bootstrap interval: [{lo:.4f}; {hi:.4f}]" if s_ok
            else f"- split S interval: not computed ({s_why})",
            f"- adequacy gate: min arm median wall {min(wall_meds.values()) / 1e6:.1f} ms >= 100 ms: "
            f"{'PASS' if wall_ok else 'FAIL'}; CI width "
            f"{'n/a' if width is None else f'{width:.4f}'} <= {ADEQUACY_MAX_CI_WIDTH}: "
            f"{'PASS' if width_ok else 'FAIL'}",
            f"- repeated-window residual reproduction sefer_hpbmin1/mi upper {hm_hi:.4f} > {GAP_UPPER}: "
            f"{'PASS' if residual_ok else 'FAIL'}",
            "- regime-SHAPE gate: deferred (requires Job W raw via `reduce --both`)",
            "- D-first suppression: requires Job W raw via `reduce --both`",
        ]
        tentative = "Z'"
        if ctrl_ok and wall_ok and width_ok and residual_ok and s_ok:
            if lo >= KERNEL_SHARE_HALF:
                tentative = "X"
            elif hi < KERNEL_SHARE_HALF:
                tentative = "Y"
        lines.append(f"tentative letter (subject to Job W D and regime-SHAPE gates): {tentative}")
        lines.append(
            f"Single task (< n_min={N_MIN}): insufficient for a class letter; no class letter is issued."
        )
    return "\n".join(lines) + "\n"


def reduce_both(warm_records, repeat_records, reps, warm_class, repeat_class):
    _require_class_key(warm_class, "reduce_both")
    _require_class_key(repeat_class, "reduce_both")
    validate_records(warm_records, SCENARIO_W, "timing", reps)
    validate_records(repeat_records, SCENARIO_R, "timing", reps)
    by_w = {(r["rep"], r["arm"]): r for r in warm_records}
    by_r = {(r["rep"], r["arm"]): r for r in repeat_records}
    lines = [
        "# P624 job summary: realloc x2 warm kernel/fault split (Job W + Job R), R=1024",
        "",
        "Entry point: installed `#[global_allocator]` via `std::alloc` only. "
        "Jobs are separate one-host jobs and are NEVER pooled; every ratio is "
        "within its own job; absolute times are never compared across jobs; "
        "classes are never mixed or pooled.",
        "",
        f"Job W CPU class (O5r, normalized): `{warm_class}`",
        f"Job R CPU class (O5r, normalized): `{repeat_class}`",
        "",
    ]
    w_lines, _ = _job_section(
        by_w, reps, SCENARIO_W, include_p609_ref=True, class_key=warm_class
    )
    lines += w_lines
    d_eval = d_evaluation(by_w, reps, warm_class)
    lines += [
        "",
        f"Job W D trigger evaluation (class `{warm_class}`; frozen; D is evaluated FIRST "
        "and suppresses X/Y/Z'):",
    ]
    for name, status in d_eval["labels"].items():
        lines.append(f"- {name}: {status}")
    if warm_class == P609_WARM_CLASS:
        lines.append(
            "P609 reference scope: class is AMD EPYC 9V74 80-Core Processor; the P609 "
            "archived reference is the same-class reference needed ONLY by D(ii)."
        )
    else:
        lines.append(
            "P609 reference scope: the P609 reference was measured on "
            f"{P609_WARM_CLASS} and is NOT used by D(i)/(iii)/(iv); "
            f"D(ii) descriptive-only on class {warm_class}."
        )
    ctrl_point, ctrl_lo, ctrl_hi, ctrl_ok = control_anchor(by_w, reps)
    lines.append(
        f"- Job W control anchor: {ctrl_point:.4f} [{ctrl_lo:.4f}; {ctrl_hi:.4f}] in "
        f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if ctrl_ok else 'FAIL'}"
    )

    lines.append("")
    r_lines, r_ratios = _job_section(
        by_r, reps, SCENARIO_R, include_p609_ref=False, class_key=repeat_class
    )
    lines += r_lines

    r_ctrl_point, r_ctrl_lo, r_ctrl_hi, r_ctrl_ok = control_anchor(by_r, reps)
    pairs = split_share_pairs(by_r, reps)
    split = split_share_ci(pairs)
    point, lo, hi, s_ok, s_why = split
    wall_ok, width_ok, wall_meds, width, _why = adequacy_gate(by_r, reps, split)
    shape_ok, shape_why = regime_shape_gate(by_w, by_r, reps)
    hm_point, hm_lo, hm_hi = r_ratios["sefer_hpbmin1/mi"]
    residual_ok = hm_hi > GAP_UPPER

    lines.extend([
        "",
        "Job R split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the paired "
        "reps (`sefer_hpbmin1 - mi`), deterministic paired bootstrap "
        f"{BOOTSTRAP_RESAMPLES} resamples, splitmix64 seed {BOOTSTRAP_SEED}:",
        f"- split S point: {point:.4f}" if point is not None else f"- split S: not computable ({s_why})",
        f"- split S 95% bootstrap interval: [{lo:.4f}; {hi:.4f}]" if s_ok
        else f"- split S interval: not computed ({s_why})",
        f"- adequacy gate: wall medians min {min(wall_meds.values()) / 1e6:.1f} ms >= 100 ms: "
        f"{'PASS' if wall_ok else 'FAIL'}; bootstrap CI width "
        f"{'n/a' if width is None else f'{width:.4f}'} <= {ADEQUACY_MAX_CI_WIDTH}: "
        f"{'PASS' if width_ok else 'FAIL'}",
        "- adequacy per-arm median wall_ns: " + ", ".join(
            f"{arm}={wall_meds[arm] / 1e6:.1f}ms" for arm in ARMS
        ),
        f"- Job R control anchor: {r_ctrl_point:.4f} [{r_ctrl_lo:.4f}; {r_ctrl_hi:.4f}] in "
        f"[{CONTROL_WINDOW[0]}, {CONTROL_WINDOW[1]}]: {'PASS' if r_ctrl_ok else 'FAIL'}",
        f"- regime-SHAPE gate (Job R per-chain medians == Job W per-rep medians for every Sefer arm): "
        f"{'PASS' if shape_ok else 'FAIL: ' + shape_why}",
        f"- repeated-window residual reproduction sefer_hpbmin1/mi upper {hm_hi:.4f} > {GAP_UPPER}: "
        f"{'PASS' if residual_ok else 'FAIL'} (interval [{hm_lo:.4f}; {hm_hi:.4f}])",
    ])

    lines.append("")
    if warm_class != repeat_class:
        lines.append(
            "CLASS STRATIFICATION: Job W class != Job R class; mixing classes in one estimate is "
            "FORBIDDEN; no cross-class pairing; each side is a single task (< n_min=3) -> "
            "INSUFFICIENT DATA (no letter)"
        )
        lines.append(
            f"one dispatch = 2 tasks; class letters require N_C >= {N_MIN} valid tasks of one class "
            "and >= 1 valid Job W and >= 1 valid Job R task"
        )
    else:
        lines.append(
            f"OUTCOME: INSUFFICIENT DATA (no letter) — class {warm_class}: "
            f"2 valid tasks < n_min={N_MIN}"
        )
        lines.append(
            f"one dispatch = 2 tasks; class letters require N_C >= {N_MIN} valid tasks "
            "and >= 1 valid Job W and >= 1 valid Job R task"
        )
    return "\n".join(lines) + "\n"
