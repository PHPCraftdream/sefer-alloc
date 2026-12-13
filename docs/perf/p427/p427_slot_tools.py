#!/usr/bin/env python3
"""P427 flush-ablation slot: strict stdlib-only reducer + selftest (fail-closed).

Task #410 / P427 (design: docs/perf/P427_FLUSH_ABLATION_DESIGN.md; slot:
docs/perf/p427/p427_slot.yml). ONE script; stdlib only; run with
`python -B -I`. The strict raw-Callgrind parser and the INDEPENDENT
toggle-window oracle (marker unique + explicit calls=1, reachability,
self-Ir sum == summary/totals, marker inclusive == total, sanity Ir bound)
are REUSED BY IMPORT from docs/perf/p426/p426_callgrind.py; the strict JSON
loader, judge-record/counters validation (exact 13 P371 slow_path keys,
exact 7 flush_lookup keys, exact scope, exact P421 phase_deltas label
sequence, duplicate-key rejection) are REUSED BY IMPORT from
docs/perf/p426/p426_slot_tools.py. Nothing is copied. NO measurement is
performed by this script.

ARMS / LABELS (actual judge — base arms `sefer` and `mi` only; the arm
parser is untouched). The slot attaches a `slot_arm` LABEL (a NEW injected
root key, never overwriting an existing key) to repeated `sefer`/`mi`
records: sefer_off = `WJ_FLUSH_ABLATE=0` (real flush route in the marker
window); sefer_off_control = env ABSENT, the SAME OFF condition run a second
time (a repeatability control sample — NO control env exists); sefer_on =
`WJ_FLUSH_ABLATE=1` (in-window flushes DIVERTED, replayed post-timer);
mi = base arm `mi` (`flush_ablation` null). Judge invocation is the existing
CLI: `g1_wild_judge <scenario> sefer|mi <seed> <scale>` — the third argument
is the SEED, not an arm.

ACTUAL RECORD SCHEMA (verified against the P461 judge source,
examples/g1_wild_judge/slow_path_diag.rs flush_ablation_json + enabled.rs
root JSON; the reducer fails closed on any deviation):
  - root `faults`: NON-NEGATIVE INTEGER, the AGGREGATE process-wide
    minor+major page-fault counter since process start (enabled.rs
    cpu_and_faults). There are NO root `minflt`/`majflt` keys. Minor/major
    per-phase faults are DERIVED only, from phase_deltas.phases[].deltas
    (sum of NON-NULL deltas; null intervals carry an explicit reason and
    contribute nothing) and are reported with that explicit scope — they
    are never compared to root `faults` (different windows);
  - root `free_window_ns`: INTEGER, marker-body-only duration, reported for
    sefer AND mi (null only outside a targeted marker window; growmix and
    grow64 only);
  - root `flush_ablation`: null for mi, else an object with EXACTLY
    {env_decision (0 off/1 on; invalid exits BEFORE any JSON so an invalid
    run produces no record), ablate_mode ('off'|'on'), window_armed,
    diverted_calls, diverted_blocks, real_flush_calls, real_flush_blocks,
    flush_calls_by_class, flush_blocks_by_class (equal-length non-negative
    int arrays, SMALL_CLASS_COUNT feature-dependent so NEVER hardcoded,
    sums == the mode's totals), flush_event_fingerprint,
    free_order_fingerprint (0x-prefixed 16-hex strings), flush_events,
    free_op_count, replayed, overflow, replay_failed,
    counter_scope:'per_marker_window'};
  - the judge already fail-closes per window (exit 2 before JSON): armed
    window with overflow>0 / replay_failed>0 / replayed != diverted; OFF
    with real_flush_calls==0 or diverted_calls!=0; ON with
    diverted_calls==0, real_flush_calls!=0, or nonzero within-window
    canonical delta. The reducer RE-VALIDATES all of this from raw JSON:
      ON : diverted_calls>0, real_flush_calls==0,
           free_interval_counters.flush_lookup.flush_canonical_calls==0,
           overflow==0, replay_failed==0, replayed==diverted_blocks;
      OFF: real_flush_calls>0, diverted_calls==0, replayed==0,
           overflow==0, replay_failed==0.

Subcommands:
  reduce --scenario S --out-dir DIR
      Validates ONE job's complete raw record set (exact sets, no extras:
      80 diagnostic window records = 20 reps x 4 labels, 40 clean
      full-scenario records, 4 Callgrind profiles + 4 judge JSON cells,
      machine.txt, bin.sha256, win_order.txt, diag_order.txt) and prints
      ALL decision statistics from the RAW data — no hand-built analysis
      table exists anywhere. Per rep: judge checksum AND seed equal across
      all four labels (fail closed); OFF/ON must agree on free_op_count and
      free_order_fingerprint (fail closed). The OFF/ON route fields —
      flush_event_fingerprint, flush_events and BOTH per-class vectors — are
      compared per rep and REPORTED as a route_changed flag (raw differences
      printed), NOT rejected: any divergence feeds the preregistered UNKNOWN
      branch. Statistics: per-rep PAIRED ratios (printed
      with numerator and denominator), geometric mean, two-sided Student t
      95% CI on the log ratios (df=19, tcrit computed from scratch via the
      regularized incomplete beta — no external table trusted).

  PREREGISTERED DECISION RULE (diagnostic window ns, ON/mi ONLY):
      - lower 95% CI bound > 1.10 (with valid oracles): whole flush removal
        is INSUFFICIENT for window parity;
      - CI crosses 1.10, or the routes/RSS materially changed (any rep
        tripping the dual RSS rule OFF vs ON, DIRECTION-AGNOSTIC:
        max(OFF,ON)/min(OFF,ON) > 1.10 AND |OFF-ON| > 64 MiB — the ON arm
        necessarily allocates/touches a large arm-time heap Vec (~256 MiB
        at grow64 scale 1), so ON > OFF is covered too; or any rep whose
        OFF/ON route fields diverge — including an
        exact batch flush_event_fingerprint difference): UNKNOWN — the
        measurements are kept, not discarded;
      - upper 95% CI bound <= 1.10: headroom ONLY — NOT a product win,
        because the diverted blocks must be (and are) returned post-window.
      OFF/mi is REPORTED as a geomean/CI ratio only and carries NO
      threshold and NO preregistered verdict: the rule concerns the
      ablation arm ON/mi, not the real-route OFF/mi observation. The owner
      separately judges the whole-scenario CLEAN sefer/mi
      comparator (no threshold applied here). OFF_control/OFF is a
      repeatability control (CI SHOULD cover 1.0; no threshold). Callgrind
      OFF/ON window-Ir ratios are INFORMATIONAL ONLY (Ir = instruction
      count, NEVER time). Every percentage is printed WITH its numerator
      and denominator.

  selftest [WORKDIR]
      Comprehensive selftest on a SYNTHETIC IN-MEMORY/TEMP fixture only:
      exact expected statistics, tcrit anchors (df 19 -> 2.093024, df 39 ->
      2.022691, df 1 -> 12.70620, df 2 -> 4.30265), a synthetic Callgrind
      profile through the real P426 parser/oracle, and negative controls
      (missing record, checksum/seed mismatch, ON/OFF oracle violations,
      replayed != diverted_blocks, class-array length/sum violations,
      fingerprint format violations, wrong counter_scope, mi with
      non-null ablation, clean record with ablation, duplicate JSON key,
      P395 identity mismatch, marker calls=2, scale omitted, mismatched
      slot_arm label), and a POSITIVE route-diff fixture whose OFF/ON
      flush-event fingerprint/event count/class vectors differ and which
      must reduce successfully, mark every rep route_changed, and print
      verdict UNKNOWN (NOT a failure) even though the ON/mi CI is exact, and
      a POSITIVE ON>OFF RSS fixture (ON peak_rss 256 MiB vs OFF 128 MiB —
      mirroring the ON arm-time Vec) whose every rep MUST trip the
      direction-agnostic dual RSS rule and produce verdict UNKNOWN (the old
      OFF/ON-directional guard missed it). No binaries, no measurements,
      nothing from docs/perf/*/results.

Fail-closed: every deviation exits nonzero. Units preserved explicitly:
free_window_ns = marker-window nanoseconds; Callgrind Ir = instruction count
(NEVER time); ratios UNITLESS. All records of one series come from ONE job on
ONE host and are never pooled across jobs or hosts.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import shutil
import statistics
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p426"))

from p426_callgrind import (  # noqa: E402
    MARKER_PREFIX,
    Fail,
    check_window,
    impl_window,
    parse_callgrind,
)
from p426_slot_tools import (  # noqa: E402
    check_counters,
    load_judge,
    strict_json_loads,
)

LABELS = ("sefer_off", "sefer_off_control", "sefer_on", "mi")
SEFER_LABELS = ("sefer_off", "sefer_off_control", "sefer_on")
BASE_ARM = {"sefer_off": "sefer", "sefer_off_control": "sefer",
            "sefer_on": "sefer", "mi": "mi"}
WANT_ENV = {"sefer_off": 0, "sefer_off_control": 0, "sefer_on": 1, "mi": 0}
FLAG_ENV = "WJ_FLUSH_ABLATE"
CLEAN_ARMS = ("sefer", "mi")
CG_LABELS = ("sefer_off", "sefer_on")
REPS = 20
DF = REPS - 1          # 19
BOUND = 1.10           # preregistered parity reference (window families)
RSS_RATIO_RULE = 1.10
RSS_DELTA_MIB = 64.0

FLUSH_KEYS = (
    "env_decision", "ablate_mode", "window_armed", "diverted_calls",
    "diverted_blocks", "real_flush_calls", "real_flush_blocks",
    "flush_calls_by_class", "flush_blocks_by_class",
    "flush_event_fingerprint", "flush_events", "free_op_count",
    "free_order_fingerprint", "replayed", "overflow", "replay_failed",
    "counter_scope",
)
INT_KEYS = ("diverted_calls", "diverted_blocks", "real_flush_calls",
            "real_flush_blocks", "flush_events", "replayed", "overflow",
            "replay_failed")
FP_KEYS = ("flush_event_fingerprint", "free_order_fingerprint")
COUNTER_SCOPE = "per_marker_window"

# --- Numerics: two-sided Student t 95% critical value from scratch -------

def _betacf(a: float, b: float, x: float) -> float:  # Lentz continued fraction
    tiny, eps = 1e-300, 3e-16
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:  # I_x(a, b)
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                + a * math.log(x) + b * math.log(1.0 - x))
    front = math.exp(ln_front)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def _t_two_sided_p(t: float, df: int) -> float:  # = I_{df/(df+t^2)}(df/2, 1/2)
    x = df / (df + t * t)
    return _betainc(df / 2.0, 0.5, x)


def tcrit_975(df: int) -> float:  # two-sided 95% critical value (bisection)
    lo, hi = 0.0, 1.0
    while _t_two_sided_p(hi, df) > 0.05:
        hi *= 2.0
        if hi > 1e9:
            raise Fail(f"tcrit bisection failed to bracket df={df}")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _t_two_sided_p(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def paired_stats(nums: list[float], dens: list[float], label: str) -> dict:
    # Per-rep paired ratios -> geomean + 95% CI on log ratios; numerator and
    # denominator stay attached per rep (never pooled into arm aggregates).
    if len(nums) != REPS or len(dens) != REPS:
        raise Fail(f"{label}: need exactly {REPS} pairs, got {len(nums)}")
    ratios = []
    for i, (n, d) in enumerate(zip(nums, dens), 1):
        ok = (isinstance(n, (int, float)) and isinstance(d, (int, float))
              and not isinstance(n, bool) and not isinstance(d, bool) and n > 0 and d > 0)
        if not ok:
            raise Fail(f"{label}: rep{i} has non-positive numerator/denominator ({n!r} / {d!r})")
        ratios.append(n / d)
    ln = [math.log(r) for r in ratios]
    mean_ln = statistics.fmean(ln)
    half = tcrit_975(DF) * statistics.stdev(ln) / math.sqrt(REPS)  # df = n-1
    return {
        "label": label,
        "ratios": ratios,
        "nums": nums,
        "dens": dens,
        "geomean": math.exp(mean_ln),
        "ci_lo": math.exp(mean_ln - half),
        "ci_hi": math.exp(mean_ln + half),
        "median": statistics.median(ratios),
    }


def _fmt_pct(num: float, den: float, what: str) -> str:  # ALWAYS num/den shown
    return (f"{what} = {100.0 * num / den:.4f}% "
            f"(numerator {num:.6g}, denominator {den:.6g})")


def _print_family(st: dict, note: str) -> None:
    print(f"\nfamily {st['label']} ({note}):")
    for i, (n, d, r) in enumerate(zip(st["nums"], st["dens"], st["ratios"]), 1):
        print(f"  rep{i}: ratio = {r:.6f} "
              f"(numerator {n:.6g}, denominator {d:.6g}) UNITLESS")
    print(f"  geomean of the {REPS} per-rep paired ratios = "
          f"{st['geomean']:.6f}")
    print(f"  median of the per-rep paired ratios = {st['median']:.6f}")
    print(f"  two-sided Student t 95% CI on the log ratios, df={DF}, "
          f"tcrit(0.975,{DF})={tcrit_975(DF):.6f}: "
          f"[{st['ci_lo']:.6f}, {st['ci_hi']:.6f}]")


def _print_decision(st: dict, materially_changed: bool, why: str) -> None:
    """The preregistered window-parity rule for ON/mi ONLY."""
    lo, hi = st["ci_lo"], st["ci_hi"]
    print(f"  preregistered rule vs parity reference {BOUND}:")
    print("  " + _fmt_pct(lo - BOUND, BOUND, "lower bound minus reference, relative to reference"))
    print("  " + _fmt_pct(hi - BOUND, BOUND, "upper bound minus reference, relative to reference"))
    if materially_changed:
        # Preregistered: valid oracles but materially changed routes/RSS
        # => UNKNOWN, overriding the CI-based verdicts below.
        verdict = (f"UNKNOWN: routes/RSS materially changed (" + why
                   + "); the measurements are kept, not discarded")
    elif lo > BOUND:
        verdict = (f"INSUFFICIENT: with valid oracles, whole flush removal does "
                   f"not reach window parity (lower 95% CI bound above {BOUND})")
    elif hi > BOUND:
        verdict = f"UNKNOWN: the 95% CI crosses {BOUND}"
    else:
        verdict = ("HEADROOM ONLY — NOT a product win: the diverted blocks must "
                   "be (and are) returned after the window")
    print(f"  verdict: {verdict}")


# --- Raw record loading / validation (exact sets, fail closed) -----------

def _load(path: str, what: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        rec = strict_json_loads(fh.read(), path)
    if not isinstance(rec, dict):
        raise Fail(f"{path}: {what} is not a JSON object")
    return rec


def _req_int(rec: dict, key: str, path: str, minimum: int = 0):
    v = rec.get(key)
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise Fail(f"{path}: root {key} must be an integer >= {minimum}, "
                   f"got {v!r}")
    return v


def _req_hex_fp(rec: dict, key: str, path: str) -> str:
    v = rec.get(key)
    if not isinstance(v, str) or not re.fullmatch(r"0x[0-9a-f]{16}", v):
        raise Fail(f"{path}: {key} must be a 0x-prefixed 16-hex-digit string, got {v!r}")
    return v


def _phase_fault_sums(rec: dict, path: str, attach: bool = False):
    """Derive minor/major page faults from phase_deltas.phases[].deltas
    (ACTUAL judge shape, examples/g1_wild_judge/phase_diag.rs). Each phase's
    `deltas` is either null (absent interval with an explicit reason — no
    measurement, contributes nothing) or an object whose minflt/majflt must
    be non-negative integers. The sum is over NON-NULL deltas only and is a
    DERIVED value over the phase_diag boundary chain (diagnostic build,
    process-wide getrusage deltas), NOT a root field and never compared
    against root `faults` (different windows)."""
    minor = major = 0
    pd = rec.get("phase_deltas")
    if pd is not None:
        phases = pd.get("phases") if isinstance(pd, dict) else None
        if not isinstance(phases, list):
            raise Fail(f"{path}: phase_deltas.phases missing or not a list")
        for i, ph in enumerate(phases):
            if not isinstance(ph, dict):
                raise Fail(f"{path}: phase_deltas.phases[{i}] is not an object")
            d = ph.get("deltas")
            if d is None:
                continue
            if not isinstance(d, dict):
                raise Fail(f"{path}: phase_deltas.phases[{i}].deltas must be an object or null, got {d!r}")
            for k, acc in (("minflt", "minor"), ("majflt", "major")):
                v = d.get(k)
                if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                    raise Fail(f"{path}: phase_deltas.phases[{i}].deltas.{k} must be a non-negative integer or null, got {v!r}")
                if acc == "minor":
                    minor += v
                else:
                    major += v
    if attach:
        rec["derived_phase_minor_faults"] = minor
        rec["derived_phase_major_faults"] = major
    return minor, major


def _check_class_array(arr: list, path: str, name: str):
    if not isinstance(arr, list) or not arr:
        raise Fail(f"{path}: flush_ablation.{name} must be a non-empty array (SMALL_CLASS_COUNT entries)")
    total = 0
    for i, v in enumerate(arr):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Fail(f"{path}: flush_ablation.{name}[{i}] must be a non-negative integer, got {v!r}")
        total += v
    return total


def _check_flush_ablation(rec: dict, label: str, path: str) -> dict:
    fa = rec.get("flush_ablation")
    if label == "mi":
        if fa is not None:
            raise Fail(f"{path}: mi record must carry flush_ablation null, got {fa!r}")
        return None
    if not isinstance(fa, dict):
        raise Fail(f"{path}: sefer record missing flush_ablation object")
    if set(fa.keys()) != set(FLUSH_KEYS):
        raise Fail(f"{path}: flush_ablation keys must be EXACTLY the P461 set, missing={sorted(set(FLUSH_KEYS) - set(fa.keys()))} extra={sorted(set(fa.keys()) - set(FLUSH_KEYS))}")
    if fa["env_decision"] != WANT_ENV[label]:
        raise Fail(f"{path}: flush_ablation.env_decision {fa['env_decision']!r} != {WANT_ENV[label]!r} for {label}")
    want_mode = "on" if label == "sefer_on" else "off"
    if fa["ablate_mode"] != want_mode:
        raise Fail(f"{path}: flush_ablation.ablate_mode {fa['ablate_mode']!r} != {want_mode!r}")
    if not isinstance(fa["window_armed"], bool):
        raise Fail(f"{path}: flush_ablation.window_armed must be a bool")
    for k in INT_KEYS:
        _req_int(fa, k, f"{path} (flush_ablation)")
    _req_int(fa, "free_op_count", f"{path} (flush_ablation)", minimum=1)
    for k in FP_KEYS:
        _req_hex_fp(fa, k, f"{path} (flush_ablation)")
    if fa["counter_scope"] != COUNTER_SCOPE:
        raise Fail(f"{path}: flush_ablation.counter_scope {fa['counter_scope']!r} != {COUNTER_SCOPE!r}")
    call_sum = _check_class_array(fa["flush_calls_by_class"], path, "flush_calls_by_class")
    block_sum = _check_class_array(fa["flush_blocks_by_class"], path, "flush_blocks_by_class")
    if len(fa["flush_calls_by_class"]) != len(fa["flush_blocks_by_class"]):
        raise Fail(f"{path}: class arrays differ in length ({len(fa['flush_calls_by_class'])} vs {len(fa['flush_blocks_by_class'])})")
    # ON/OFF activation + equivalence oracles, re-validated from raw JSON
    if label == "sefer_on":
        if fa["diverted_calls"] <= 0:
            raise Fail(f"{path}: ON activation oracle: diverted_calls must be > 0")
        if fa["real_flush_calls"] != 0:
            raise Fail(f"{path}: ON equivalence oracle: real_flush_calls must be 0")
        counters = rec.get("free_interval_counters")
        canon = (counters or {}).get("flush_lookup", {}) or {}
        if canon.get("flush_canonical_calls") != 0:
            raise Fail(f"{path}: ON oracle: within-window flush_lookup.flush_canonical_calls must be 0")
        if fa["overflow"] != 0 or fa["replay_failed"] != 0:
            raise Fail(f"{path}: ON oracle: overflow/replay_failed must be 0")
        if fa["replayed"] != fa["diverted_blocks"]:
            raise Fail(f"{path}: ON equivalence oracle: replayed {fa['replayed']} != diverted_blocks {fa['diverted_blocks']}")
        if call_sum != fa["diverted_calls"] or block_sum != fa["diverted_blocks"]:
            raise Fail(f"{path}: ON class-array sums ({call_sum}/{block_sum}) != diverted totals ({fa['diverted_calls']}/{fa['diverted_blocks']})")
    else:  # sefer_off / sefer_off_control
        if fa["real_flush_calls"] <= 0:
            raise Fail(f"{path}: OFF activation oracle: real_flush_calls must be > 0")
        if fa["diverted_calls"] != 0 or fa["replayed"] != 0:
            raise Fail(f"{path}: OFF oracle: diverted_calls/replayed must be 0")
        if fa["overflow"] != 0 or fa["replay_failed"] != 0:
            raise Fail(f"{path}: OFF oracle: overflow/replay_failed must be 0")
        if call_sum != fa["real_flush_calls"] or block_sum != fa["real_flush_blocks"]:
            raise Fail(f"{path}: OFF class-array sums ({call_sum}/{block_sum}) != real-flush totals ({fa['real_flush_calls']}/{fa['real_flush_blocks']})")
    return fa


def load_win_record(path: str, scenario: str, label: str, rep: int,
                    scale: float = 1.0) -> dict:
    rec = _load(path, "diagnostic window record")
    for key, want in (("slot_arm", label), ("arm", BASE_ARM[label]),
                      ("scenario", scenario), ("rep", rep)):
        if rec.get(key) != want:
            raise Fail(f"{path}: {key} mismatch: {rec.get(key)!r} != {want!r}")
    if rec.get("scale") is None or float(rec.get("scale")) != scale:
        raise Fail(f"{path}: scale mismatch/missing (want {scale})")
    pd = rec.get("phase_deltas")
    if not isinstance(pd, dict) or pd.get("scenario") != scenario:
        raise Fail(f"{path}: diagnostic record must carry a phase_deltas object for scenario "
                   f"{scenario!r} (the judge's diagnostic-build marker; DIAGNOSTIC window series; "
                   "only the clean build series is clean)")
    seed = rec.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise Fail(f"{path}: root seed must be an integer")
    wns = rec.get("free_window_ns")
    if isinstance(wns, bool) or not isinstance(wns, int) or wns <= 0:
        raise Fail(f"{path}: root free_window_ns must be a positive INTEGER (marker-body-only duration), got {wns!r}")
    fa = _check_flush_ablation(rec, label, path)
    # P426 nested counters + exact P421 phase labels (imported validator):
    counters = rec.get("free_interval_counters")
    if not isinstance(counters, dict):
        raise Fail(f"{path}: missing free_interval_counters object")
    check_counters(rec, counters, BASE_ARM[label], scenario, path)
    _req_int(rec, "peak_rss", path, minimum=1)
    # ACTUAL judge schema (examples/g1_wild_judge/enabled.rs): the root
    # carries an AGGREGATE process-wide `faults` counter (minor+major since
    # process start); there are NO root `minflt`/`majflt` keys. Per-phase
    # minor/major faults come only from phase_deltas deltas (null intervals
    # carry no measurement and contribute nothing).
    _req_int(rec, "faults", path)
    _phase_fault_sums(rec, path, attach=True)
    if rec.get("checksum") is None:
        raise Fail(f"{path}: checksum missing")
    _req_int(rec, "ops", path, minimum=1)
    return rec, fa, seed


def load_clean_record(path: str, scenario: str, arm: str, rep: int) -> dict:
    rec = _load(path, "clean full-scenario record")
    for key, want in (("slot_arm", arm), ("scenario", scenario),
                      ("arm", arm), ("rep", rep)):
        if rec.get(key) != want:
            raise Fail(f"{path}: {key} mismatch: {rec.get(key)!r} != {want!r}")
    if rec.get("scale") is None or float(rec.get("scale")) != 1.0:
        raise Fail(f"{path}: clean record must carry scale 1")
    if "phase_deltas" in rec:
        raise Fail(f"{path}: CLEAN full-scenario record must NOT carry phase_deltas (clean production build)")
    if "flush_ablation" in rec:
        raise Fail(f"{path}: CLEAN full-scenario record must NOT carry flush_ablation")
    ns = rec.get("ns_per_op")
    if not isinstance(ns, (int, float)) or isinstance(ns, bool) or ns <= 0:
        raise Fail(f"{path}: ns_per_op missing/invalid")
    _req_int(rec, "peak_rss", path, minimum=1)
    # Root faults: same ACTUAL judge aggregate counter (no root
    # minflt/majflt exists). The CLEAN build carries NO phase_deltas
    # (phase_diag off), so no per-phase fault derivation applies here.
    _req_int(rec, "faults", path)
    if rec.get("checksum") is None:
        raise Fail(f"{path}: checksum missing")
    _req_int(rec, "ops", path, minimum=1)
    seed = rec.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise Fail(f"{path}: root seed must be an integer")
    return rec, seed


def _expect_exact_set(outdir: str, names: list[str], group: str) -> None:
    present = set(os.listdir(outdir))
    missing = [n for n in names if n not in present]
    if missing:
        raise Fail(f"{outdir}: {group} missing records: {missing[:8]}...")
    prefixes = tuple(n.split("_rep")[0] for n in names)
    extras = sorted(p for p in present if p.startswith(prefixes) and p not in set(names))
    if extras:
        raise Fail(f"{outdir}: {group} has EXTRA records: {extras[:8]}...")


def _cg_identity_with_key(prof, mkey, counters, label: str) -> int:
    """P395 §5.1.1 same-window identity for a SEFER Callgrind cell (OFF or
    ON): find + rescue == window impl calls, absence maps to zero
    (impl_window is imported from p426_callgrind)."""
    _present, cg_impl = impl_window(prof, mkey)
    slow = counters["slow_path"]
    find = slow["slow_find_segment_calls"]
    rescue = slow["slow_find_impl_forced_rescue_calls"]
    if find + rescue != cg_impl:
        raise Fail(f"{label}: same-window identity FAILS (P395 §5.1.1): "
                   f"find {find} + rescue {rescue} != cg_impl_calls {cg_impl}")
    return cg_impl


# --- reduce ---------------------------------------------------------------

def run_reduce(scenario: str, outdir: str) -> dict:
    marker = f"{MARKER_PREFIX}{scenario}_interval"

    win_names = [f"rec_win_{scenario}_{lab}_rep{r}.json"
                 for r in range(1, REPS + 1) for lab in LABELS]
    clean_names = [f"rec_clean_{scenario}_{a}_rep{r}.json"
                   for r in range(1, REPS + 1) for a in CLEAN_ARMS]
    cg_names = [f"callgrind_{scenario}_{lab}_rep{r}.out"
                for r in (1, 2) for lab in CG_LABELS]
    judge_names = [f"judge_{scenario}_{lab}_rep{r}.json"
                   for r in (1, 2) for lab in CG_LABELS]
    _expect_exact_set(outdir, win_names, "diagnostic window series")
    _expect_exact_set(outdir, clean_names, "clean full-scenario series")
    _expect_exact_set(outdir, cg_names, "Callgrind OFF/ON outputs")
    _expect_exact_set(outdir, judge_names, "Callgrind judge JSON cells")
    for req in ("machine.txt", "bin.sha256", "win_order.txt", "diag_order.txt"):
        if not os.path.isfile(os.path.join(outdir, req)):
            raise Fail(f"{outdir}: required provenance file {req} missing")
    with open(os.path.join(outdir, "bin.sha256"), encoding="utf-8") as fh:
        sha_lines = [l.strip() for l in fh if l.strip()]
    if len(sha_lines) < 2 or any(len(l.split()) != 2 or len(l.split()[0]) != 64 for l in sha_lines):
        raise Fail(f"{outdir}: bin.sha256 must carry >=2 '<64-hex> <path>' lines (clean AND diagnostic hashes)")
    with open(os.path.join(outdir, "machine.txt"), encoding="utf-8") as fh:
        machine = fh.read().strip()
    if not machine:
        raise Fail(f"{outdir}: machine.txt is empty (host identity REQUIRED)")
    leader = {}
    with open(os.path.join(outdir, "win_order.txt"), encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2:
                leader[parts[0]] = parts[1]
    if set(leader.keys()) != {str(r) for r in range(1, REPS + 1)}:
        raise Fail(f"{outdir}: win_order.txt must map reps 1..{REPS} to a "
                   "leader label")
    leads = list(leader.values())
    if sorted(leads) != sorted(LABELS * (REPS // len(LABELS))):
        raise Fail(f"{outdir}: win_order.txt rotation must let each label "
                   f"lead exactly {REPS // len(LABELS)} times, got {leads}")

    # ---- diagnostic window series (labels OFF/OFF_CONTROL/ON/mi) ----
    win: dict = {lab: {} for lab in LABELS}
    fas: dict = {lab: {} for lab in LABELS}
    route_changed: dict = {}
    for rep in range(1, REPS + 1):
        rep_cks, rep_seeds, rep_ops = set(), set(), set()
        for lab in LABELS:
            path = os.path.join(outdir, f"rec_win_{scenario}_{lab}_rep{rep}.json")
            rec, fa, seed = load_win_record(path, scenario, lab, rep)
            win[lab][rep], fas[lab][rep] = rec, fa
            rep_cks.add(str(rec["checksum"]))
            rep_seeds.add(seed)
            rep_ops.add(rec["ops"])
        for name, vals in (("checksum", rep_cks), ("seed", rep_seeds),
                           ("root ops", rep_ops)):
            if len(vals) != 1:
                raise Fail(f"{scenario} window rep{rep}: {name} mismatch across the 4 labels: {sorted(vals)}")
        # OFF/ON workload identity (FAIL CLOSED) ...
        off, on, ctrl = fas["sefer_off"][rep], fas["sefer_on"][rep], fas["sefer_off_control"][rep]
        for key in ("free_op_count", "free_order_fingerprint"):
            if off[key] != on[key]:
                raise Fail(f"{scenario} rep{rep}: OFF/ON {key} mismatch: {off[key]!r} != {on[key]!r}")
        for key in ("free_op_count", "free_order_fingerprint"):
            if ctrl[key] != off[key]:
                raise Fail(f"{scenario} rep{rep}: OFF_control/OFF {key} mismatch: {ctrl[key]!r} != {off[key]!r}")
        # Route-change accounting (NOT fail-closed): differing flush-event
        # fingerprint/event count or per-class vectors mean the real and
        # diverted routes did materially different work. This is recorded
        # per rep (raw differences kept, never a rejection) and feeds the
        # preregistered UNKNOWN branch: valid oracles + materially changed
        # routes => UNKNOWN, measurements kept.
        diffs = []
        if off["flush_events"] != on["flush_events"]:
            diffs.append(f"flush_events {off['flush_events']} != {on['flush_events']}")
        if off["flush_event_fingerprint"] != on["flush_event_fingerprint"]:
            diffs.append("flush_event_fingerprint "
                         f"{off['flush_event_fingerprint']} != {on['flush_event_fingerprint']}")
        for name in ("flush_calls_by_class", "flush_blocks_by_class"):
            o, n = off[name], on[name]
            if len(o) != len(n):
                diffs.append(f"{name}: lengths differ ({len(o)} vs {len(n)})")
            pair = [f"class{i}: OFF {a} vs ON {b}"
                    for i, (a, b) in enumerate(zip(o, n)) if a != b]
            if pair:
                diffs.append(f"{name}: " + "; ".join(pair))
        route_changed[rep] = diffs

    # ---- clean full-scenario series ----
    clean: dict = {a: {} for a in CLEAN_ARMS}
    for rep in range(1, REPS + 1):
        cks, seeds = set(), set()
        for arm in CLEAN_ARMS:
            path = os.path.join(outdir, f"rec_clean_{scenario}_{arm}_rep{rep}.json")
            clean[arm][rep], seed = load_clean_record(path, scenario, arm, rep)
            cks.add(str(clean[arm][rep]["checksum"]))
            seeds.add(seed)
        if len(cks) != 1 or len(seeds) != 1:
            raise Fail(f"{scenario} clean rep{rep}: checksum/seed mismatch inside the sefer/mi pair")

    # ---- families ----
    rng = range(1, REPS + 1)
    fam = {}
    for label, num_lab, den_lab in (("ON/mi", "sefer_on", "mi"),
                                    ("OFF/mi", "sefer_off", "mi"),
                                    ("OFF_control/OFF", "sefer_off_control", "sefer_off")):
        fam[label] = paired_stats([win[num_lab][r]["free_window_ns"] for r in rng],
                                  [win[den_lab][r]["free_window_ns"] for r in rng], label)
    fam["clean sefer/mi"] = paired_stats([clean["sefer"][r]["ns_per_op"] for r in rng],
                                         [clean["mi"][r]["ns_per_op"] for r in rng],
                                         "clean sefer/mi (full scenario)")

    # ---- Callgrind OFF/ON cells (P426 parser + window oracle reused) ----
    cg = {}
    for lab in CG_LABELS:
        irs = []
        for rep in (1, 2):
            label = f"{scenario}/{lab}/cg_rep{rep}"
            prof = parse_callgrind(os.path.join(
                outdir, f"callgrind_{scenario}_{lab}_rep{rep}.out"))
            mkey = check_window(prof, marker, label, allow_synthetic=False)
            jpath = os.path.join(outdir,
                                 f"judge_{scenario}_{lab}_rep{rep}.json")
            jrec, fa, _seed = load_win_record(jpath, scenario, lab, rep,
                                              scale=0.125)
            # load_judge (imported P426 validator) on the SAME record with
            # its base arm (`sefer`): strict counters/phase validation.
            _rec2, counters, _ops = load_judge(jpath, scenario, "sefer",
                                               rep, "0.125")
            impl_n = _cg_identity_with_key(prof, mkey, counters, label)
            irs.append((prof.total_ir, impl_n, fa))
        cg[lab] = irs

    # ---- RSS / fault risks (OFF vs ON diagnostic records), dual rule ----
    # DIRECTION-AGNOSTIC (task #410 second-pass fix): the ON arm necessarily
    # allocates/touches a large arm-time heap Vec (~v.len() + slack entries
    # x 16 B; at grow64 scale 1 about 256 MiB), so ON can legitimately have
    # the HIGHER peak_rss. The old OFF/ON-only guard (ratio = OFF/ON,
    # delta = OFF-ON) missed exactly that direction. Both directions are
    # now covered: ratio = max(OFF,ON)/min(OFF,ON) > 1.10 AND
    # |OFF-ON| > 64 MiB, with the raw direction kept explicit.
    rss_ratios, rss_deltas, risks = [], [], 0
    rss_directions: list[str] = []
    for rep in range(1, REPS + 1):
        on_rss = win["sefer_on"][rep]["peak_rss"]
        off_rss = win["sefer_off"][rep]["peak_rss"]
        ratio = max(off_rss, on_rss) / min(off_rss, on_rss)
        delta_mib = abs(off_rss - on_rss) / 1048576.0  # peak_rss is BYTES (real judge field)
        direction = ("OFF>ON" if off_rss > on_rss else
                     "ON>OFF" if on_rss > off_rss else "equal")
        rss_ratios.append(ratio)
        rss_deltas.append(delta_mib)
        rss_directions.append(direction)
        if ratio > RSS_RATIO_RULE and delta_mib > RSS_DELTA_MIB:
            risks += 1
    return {
        "scenario": scenario, "machine": machine, "sha_lines": sha_lines,
        "leader": leader, "win": win, "clean": clean, "fam": fam, "cg": cg,
        "rss_ratios": rss_ratios, "rss_deltas": rss_deltas,
        "rss_directions": rss_directions, "risks": risks,
        "route_changed": route_changed,
        "route_changed_reps": sum(1 for d in route_changed.values() if d),
    }


def cmd_reduce(args) -> int:
    res = run_reduce(args.scenario, args.out_dir)
    print(f"P427 flush-ablation reduce — scenario {res['scenario']} (ONE job, "
          f"ONE host, never pooled; ALL numbers computed from the raw records "
          f"in {args.out_dir}; no analysis table exists)")
    print(f"host identity (machine.txt):\n{res['machine']}")
    print("binary SHA-256 (clean + diagnostic):")
    for l in res["sha_lines"]:
        print(f"  {l}")
    print("rotation leaders (win_order.txt): "
          + str({r: res["leader"][r] for r in sorted(res["leader"], key=int)}))
    print("workload equality (verified, fail closed): checksum, seed and ops "
          "equal across the 4 labels of every rep; OFF/ON agree per rep on "
          "free_op_count and free_order_fingerprint (fail closed); OFF/ON "
          "route fields (flush_event_fingerprint, flush_events, both "
          "per-class vectors) are compared per rep and REPORTED as "
          "route-change evidence, never rejected; clean pairs agree on "
          "checksum and seed")
    print("\n=== OFF/ON route-change accounting (per rep; NOT fail-closed — "
          "a divergence is reported with raw differences and feeds the "
          "preregistered UNKNOWN branch, never a rejection) ===")
    for rep in range(1, REPS + 1):
        diffs = res["route_changed"][rep]
        print(f"  rep{rep}: " + ("routes materially changed: " + "; ".join(diffs)
                                  if diffs else
                                  "route unchanged (flush-event fingerprint, "
                                  "event count and both class vectors identical)"))
    print(f"  reps with materially changed route = "
          f"{res['route_changed_reps']}/{REPS}")
    print("\n=== diagnostic native window series (scale 1, diagnostic build; "
          "labels OFF/OFF_CONTROL/ON/mi on base arms sefer/mi; "
          "free_window_ns = marker-body ns, NEVER Callgrind Ir) ===")
    rss_bad = res["risks"] > 0
    route_bad = res["route_changed_reps"] > 0
    why = (f"{res['risks']}/{REPS} reps trip the dual RSS rule; "
           f"{res['route_changed_reps']}/{REPS} reps have OFF/ON route "
           "divergence (flush-event fingerprint/event count or class vectors)")
    for label, note in (
            ("ON/mi", "sefer_on / mi window ns (whole flush removal vs mi)"),
            ("OFF/mi", "sefer_off / mi window ns (real route vs mi)"),
            ("OFF_control/OFF", "second OFF control sample / OFF — "
             "repeatability control, CI SHOULD cover 1.0; NO threshold")):
        st = res["fam"][label]
        _print_family(st, note)
        if label == "ON/mi":
            _print_decision(st, rss_bad or route_bad, why)
        else:
            if label == "OFF/mi":
                print("  OFF/mi: REPORTED ratio only — NO threshold, NO "
                      "preregistered verdict (the rule is ON/mi only)")
            else:
                cov = st["ci_lo"] <= 1.0 <= st["ci_hi"]
                print(f"  OFF_control/OFF CI covers 1.0: {cov} (if false, "
                      "OFF-vs-OFF repeatability is poor — a VALIDITY risk)")
    print("\n=== Callgrind OFF/ON (diagnostic build, scale 0.125; Ir = "
          "instruction count, NEVER time; P426 window oracle PASSED per cell "
          "(marker explicit calls=1, self-Ir sum == summary/totals, P395 "
          "§5.1.1 identity); base arm sefer, slot labels sefer_off/sefer_on) "
          "===")
    cg_pairs = []
    for rep in (1, 2):
        off_ir = res["cg"]["sefer_off"][rep - 1][0]
        on_ir = res["cg"]["sefer_on"][rep - 1][0]
        cg_pairs.append(off_ir / on_ir)
        print(f"  cg rep{rep}: OFF {off_ir} Ir / ON {on_ir} Ir = "
              f"{off_ir / on_ir:.6f} (UNITLESS Ir/Ir; NOT time)")
    print(f"  median OFF/ON window-Ir ratio = "
          f"{statistics.median(cg_pairs):.6f} (2 reps, deterministic repeats "
          "possible; INFORMATIONAL only)")
    print("\n=== clean full-scenario comparator (CLEAN production binary, "
          "scale 1, full-scenario ns_per_op; judged SEPARATELY by the owner — "
          "NO threshold here; never bridged to the diagnostic window series "
          "or the Callgrind Ir) ===")
    _print_family(res["fam"]["clean sefer/mi"],
                  "clean sefer / mi full-scenario ns_per_op")
    print("\n=== RSS / fault RISKS (OFF vs ON diagnostic peak_rss; "
          "DIRECTION-AGNOSTIC dual rule ratio = max(OFF,ON)/min(OFF,ON) "
          "> 1.10 AND |OFF-ON| > 64 MiB — the ON arm allocates a large "
          "arm-time Vec (~256 MiB at grow64 scale 1), so ON > OFF is a "
          "real risk direction too; RISK flag feeding UNKNOWN, never a "
          "closure; peak_rss in bytes, delta in MiB) ===")
    geo_rss = math.exp(statistics.fmean(math.log(r) for r in res["rss_ratios"]))
    for rep, (r, d, dirn) in enumerate(zip(res["rss_ratios"],
                                           res["rss_deltas"],
                                           res["rss_directions"]), 1):
        off_rss = res["win"]["sefer_off"][rep]["peak_rss"]
        on_rss = res["win"]["sefer_on"][rep]["peak_rss"]
        num, den = max(off_rss, on_rss), min(off_rss, on_rss)
        flag = "RISK" if (r > RSS_RATIO_RULE and d > RSS_DELTA_MIB) else "ok"
        print(f"  rep{rep}: direction {dirn} (OFF {off_rss} bytes, ON "
              f"{on_rss} bytes); max/min peak_rss ratio = {r:.6f} (numerator "
              f"{num} bytes, denominator {den} bytes); |OFF-ON| delta = "
              f"{d:.1f} MiB -> {flag}")
    print(f"  geomean max/min peak_rss ratio = {geo_rss:.6f}; max delta = "
          f"{max(res['rss_deltas']):.1f} MiB; reps tripping BOTH halves = "
          f"{res['risks']}/{REPS}")
    print("  " + _fmt_pct(max(0.0, geo_rss - RSS_RATIO_RULE), RSS_RATIO_RULE,
                          "geomean ratio excess over 1.10"))
    print("  root `faults` per label (ACTUAL judge field: AGGREGATE process-"
          "wide minor+major page faults since process start, enabled.rs "
          "cpu_and_faults; raw sums over all reps):")
    for lab in LABELS:
        tot_f = sum(res["win"][lab][r]["faults"] for r in range(1, REPS + 1))
        print(f"  {lab}: total root faults = {tot_f} ({REPS} reps)")
    print("  DERIVED phase faults per label (scope: diagnostic build ONLY — "
          "sum of NON-NULL phase_deltas.phases[].deltas.minflt/majflt over "
          "the phase_diag boundary chain, process-wide getrusage deltas; "
          "null intervals contribute nothing; NOT comparable to root "
          "`faults`, different windows; raw sums over all reps):")
    for lab in LABELS:
        tot_min = sum(res["win"][lab][r]["derived_phase_minor_faults"]
                      for r in range(1, REPS + 1))
        tot_maj = sum(res["win"][lab][r]["derived_phase_major_faults"]
                      for r in range(1, REPS + 1))
        print(f"  {lab}: derived phase minflt = {tot_min}, derived phase "
              f"majflt = {tot_maj} ({REPS} reps)")
    # clean series root faults (clean build: no phase_deltas, root only)
    for arm in CLEAN_ARMS:
        tot_f = sum(res["clean"][arm][r]["faults"] for r in range(1, REPS + 1))
        print(f"  clean {arm}: total root faults = {tot_f} ({REPS} reps; "
              "clean build carries no phase_deltas)")
    held = sum(res["win"]["sefer_on"][r]["flush_ablation"]["diverted_blocks"]
               for r in range(1, REPS + 1))
    print(f"  sefer_on total diverted_blocks = {held} (raw sum; all replayed "
          "post-window — held only for the window's duration)")
    print("\nDECISION SCOPE: the preregistered rule is evaluated ONLY on the "
          "diagnostic window family ON/mi ONLY, THIS host and "
          "scenario; UNKNOWN if a CI crosses the reference or routes/RSS "
          "materially changed; a pass is headroom only, NOT a product win "
          "(diverted blocks are returned). The whole-scenario clean sefer/mi "
          "comparison is judged SEPARATELY by the owner. Nothing here is a "
          "product claim; OFF/ON are a diagnostic ablation, not a shipping "
          "mode.")
    return 0

# --- selftest (synthetic in-memory/temp fixture ONLY — no measurements) ---

def _synthetic_fa(label, rep, calls, blocks, class_calls, class_blocks,
                  free_ops, fp_free, fp_event, events):
    return {
        "env_decision": 1 if label == "sefer_on" else 0,
        "ablate_mode": "on" if label == "sefer_on" else "off",
        "window_armed": label == "sefer_on",
        "diverted_calls": calls if label == "sefer_on" else 0,
        "diverted_blocks": blocks if label == "sefer_on" else 0,
        "real_flush_calls": 0 if label == "sefer_on" else calls,
        "real_flush_blocks": 0 if label == "sefer_on" else blocks,
        "flush_calls_by_class": class_calls,
        "flush_blocks_by_class": class_blocks,
        "flush_event_fingerprint": fp_event, "flush_events": events,
        "free_op_count": free_ops, "free_order_fingerprint": fp_free,
        "replayed": blocks if label == "sefer_on" else 0,
        "overflow": 0, "replay_failed": 0,
        "counter_scope": "per_marker_window",
    }


def _synthetic_win_record(scenario, label, rep, free_window_ns, peak_rss_kib,
                          checksum="ck", seed=7, ops=1000,
                          on_route_diff=False):
    from p426_slot_tools import SLOW_COUNTERS, FLUSH_COUNTERS
    if label == "mi":
        slow = {k: None for k in SLOW_COUNTERS}
        flush = {k: None for k in FLUSH_COUNTERS}
        fa = None
    else:
        slow = {k: 0 for k in SLOW_COUNTERS}
        flush = {k: 0 for k in FLUSH_COUNTERS}
        # OFF and ON share the logical-free/flush-event accounting (required
        # equal per rep); totals follow the mode.
        calls, blocks = 3 + rep, 6 + 2 * rep
        fa = _synthetic_fa(
            label, rep, calls, blocks, [2, calls - 2], [4, blocks - 4],
            free_ops=90 + rep, fp_free="0x0011223344556677",
            fp_event="0x0102030405060708", events=2 * rep)
        if label == "sefer_on" and on_route_diff:
            # Same diverted totals (per-mode sum oracles still pass) but a
            # materially different route: different class distribution,
            # event count and event fingerprint.
            fa["flush_calls_by_class"] = [1, calls - 1]
            fa["flush_blocks_by_class"] = [2, blocks - 2]
            fa["flush_events"] = 2 * rep + 1
            fa["flush_event_fingerprint"] = "0x1112030405060708"
    labels = {"growmix": ["fill_complete", "free_complete", "window_end"],
              "grow64": ["post_last_allocation", "post_last_free",
                         "window_end"]}[scenario]
    return {
        "scenario": scenario, "slot_arm": label, "arm": BASE_ARM[label],
        "rep": rep, "seed": seed, "scale": 1.0,
        "free_window_ns": free_window_ns, "peak_rss": peak_rss_kib * 1024,  # fixture arg is KiB; the record carries BYTES like the real judge
        "faults": 400 + rep, "checksum": checksum, "ops": ops,
        "free_interval_counters": {"slow_path": slow, "flush_lookup": flush,
                                   "scope": "within_callgrind_free_marker_after_p421_start_boundary_mark"},
        "phase_deltas": {"scenario": scenario,
                         "phases": [{"label": l,
                                     "deltas": {"minflt": 10 + rep,
                                                "majflt": 0}}
                                    for l in labels]},
        "flush_ablation": fa,
    }


def _synthetic_clean_record(scenario, arm, rep, ns_per_op, checksum="ck",
                            seed=7, ops=1000):
    return {"scenario": scenario, "slot_arm": arm, "arm": arm, "rep": rep,
            "seed": seed, "scale": 1.0, "ns_per_op": ns_per_op,
            "peak_rss": 50000 + rep, "faults": 300 + rep,
            "checksum": checksum, "ops": ops}


SYNTH_CG = """version: 1
creator: callgrind-3.22
pid: 427
cmd: synthetic-p427
positions: line
events: Ir
ob= judge
fn= main
10 0
cfn= callgrind_free_{scenario}_interval
calls=1 100
100 {total}
fn= callgrind_free_{scenario}_interval
100 {marker_ir}
cfn= flush_run
calls=1 200
200 {rest_ir}
fn= flush_run
200 {rest_ir}
summary: {total}
totals: {total}
"""


def _write_fixture(outdir: str, scenario: str, base: dict) -> None:
    def put(name, text):
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as fh: fh.write(text)
    def dump(name, obj):
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as fh: json.dump(obj, fh)
    put("machine.txt", "scenario: x\nhost: synthetic-host\n")
    put("bin.sha256", "".join(f"{i:064x} vj-{n}\n"
                              for i, n in enumerate(("clean", "diag"))))
    put("win_order.txt", "".join(f"{r} {LABELS[(r - 1) % 4]}\n"
                                 for r in range(1, REPS + 1)))
    put("diag_order.txt", "1 sefer_off\n2 sefer_on\n")
    for rep in range(1, REPS + 1):
        cks = f"ck{rep:02d}"
        for lab in LABELS:
            dump(f"rec_win_{scenario}_{lab}_rep{rep}.json",
                 _synthetic_win_record(scenario, lab, rep,
                                       base["win_ns"][lab](rep),
                                       base["rss_kib"][lab](rep), cks,
                                       on_route_diff=base.get(
                                           "on_route_diff", lambda r: False)(rep)))
        for arm in CLEAN_ARMS:
            dump(f"rec_clean_{scenario}_{arm}_rep{rep}.json",
                 _synthetic_clean_record(scenario, arm, rep,
                                         base["clean_ns"][arm](rep), cks))
    for rep in (1, 2):
        for lab in CG_LABELS:
            put(f"callgrind_{scenario}_{lab}_rep{rep}.out",
                SYNTH_CG.format(scenario=scenario, marker_ir=600_000,
                                rest_ir=400_000, total=1_000_000))
            rec = _synthetic_win_record(scenario, lab, rep, 1, 1, f"ck{rep:02d}")
            rec["scale"] = 0.125
            dump(f"judge_{scenario}_{lab}_rep{rep}.json", rec)


def _expect_fail(outdir, scenario, exc_list, what):
    try:
        run_reduce(scenario, outdir)
    except Fail as e:
        exc_list.append(f"{what}: OK (Fail: {str(e)[:80]})")
        return
    raise Fail("negative control DID NOT fail: " + what)


def run_selftest(workdir: str | None) -> int:
    from p426_slot_tools import SLOW_COUNTERS, FLUSH_COUNTERS
    assert SLOW_COUNTERS[0] == "slow_find_segment_calls"
    assert SLOW_COUNTERS[-1] == "slow_find_impl_forced_rescue_calls"
    assert FLUSH_COUNTERS[0] == "flush_canonical_calls"
    oks: list[str] = []

    for df, want in ((19, 2.093024), (39, 2.022691), (1, 12.70620),
                     (2, 4.30265)):
        got = tcrit_975(df)
        assert abs(got - want) < 2e-5, (df, got, want)
        oks.append(f"tcrit(0.975,{df}) = {got:.6f} matches {want}")

    tmp = tempfile.mkdtemp(prefix="p427-selftest-")
    if workdir:
        tmp = workdir
    os.makedirs(tmp, exist_ok=True)
    try:
        scen = "growmix"
        # constant-ratio fixture: every family ratio exact
        d1 = os.path.join(tmp, "const")
        os.makedirs(d1)
        base = {
            "win_ns": {lab: (lambda rep, m=m: 10000 * m) for lab, m in
                       (("sefer_on", 12), ("mi", 10), ("sefer_off", 10),
                        ("sefer_off_control", 10))},
            "rss_kib": {"sefer_on": lambda rep: 102400,
                        "sefer_off": lambda rep: 204800,
                        "sefer_off_control": lambda rep: 204800,
                        "mi": lambda rep: 51200},
            "clean_ns": {"sefer": lambda rep: 1.15, "mi": lambda rep: 1.0},
        }
        _write_fixture(d1, scen, base)
        st = run_reduce(scen, d1)
        f = st["fam"]
        assert abs(f["ON/mi"]["geomean"] - 1.2) < 1e-12
        assert abs(f["ON/mi"]["ci_lo"] - 1.2) < 1e-9
        assert abs(f["ON/mi"]["ci_hi"] - 1.2) < 1e-9  # zero spread -> point CI
        assert abs(f["OFF/mi"]["geomean"] - 1.0) < 1e-12
        assert abs(f["OFF_control/OFF"]["geomean"] - 1.0) < 1e-12
        assert abs(f["clean sefer/mi"]["geomean"] - 1.15) < 1e-12
        assert all(abs(r - 2.0) < 1e-12 for r in st["rss_ratios"])
        assert st["risks"] == REPS  # 2.0 > 1.10 and +100 MiB > 64 MiB
        oks.append("constant fixture: ON/mi geomean==CI==1.2 exactly, "
                   "OFF/mi==OFF_control/OFF==1.0, RSS risks 20/20")
        # derived phase faults: 3 phases x (10+rep) minflt, 0 majflt per rep;
        # root `faults` per record = 400+rep
        assert st["win"]["sefer_on"][1]["derived_phase_minor_faults"] == 33
        assert st["win"]["sefer_on"][1]["derived_phase_major_faults"] == 0
        assert st["win"]["sefer_on"][1]["faults"] == 401
        assert st["clean"]["sefer"][1]["faults"] == 301
        oks.append("fault fields: root `faults` aggregate validated per "
                   "record; derived phase minflt/majflt summed from NON-NULL "
                   "phase_deltas deltas only")

        # varied fixture: independent recomputation of geomean + CI
        d2 = os.path.join(tmp, "varied")
        os.makedirs(d2)
        nums = [1.0 + 0.01 * ((i * 7) % 13) for i in range(REPS)]
        base2 = {
            "win_ns": {"sefer_on": lambda rep: int(10000 * nums[rep - 1]),
                       "mi": lambda rep: 10000,
                       "sefer_off": lambda rep: 9000,
                       "sefer_off_control": lambda rep: 9000},
            "rss_kib": {"sefer_on": lambda rep: 102400,
                        "sefer_off": lambda rep: 102400,
                        "sefer_off_control": lambda rep: 102400,
                        "mi": lambda rep: 51200},
            "clean_ns": {"sefer": lambda rep: 1.0, "mi": lambda rep: 1.0},
        }
        _write_fixture(d2, scen, base2)
        st2 = run_reduce(scen, d2)
        ln = [math.log(n) for n in nums]
        mean_ln = sum(ln) / REPS
        var = sum((x - mean_ln) ** 2 for x in ln) / (REPS - 1)
        half = tcrit_975(DF) * math.sqrt(var / REPS)
        f2 = st2["fam"]["ON/mi"]
        assert abs(f2["geomean"] - math.exp(mean_ln)) < 1e-12
        assert abs(f2["ci_hi"] - math.exp(mean_ln + half)) < 1e-9
        assert abs(f2["ci_lo"] - math.exp(mean_ln - half)) < 1e-9
        assert st2["risks"] == 0
        oks.append("varied fixture: geomean/CI match an independent "
                   "recomputation; zero-RSS-delta fixture flags 0 risks")

        # positive route-diff fixture: OFF/ON flush-event fingerprint, event
        # count and class vectors differ -> every rep route_changed, reduce
        # SUCCEEDS, and the ON/mi verdict is UNKNOWN (NOT a failure) even
        # though the ON/mi CI is an exact point interval above 1.10.
        d3 = os.path.join(tmp, "routediff")
        os.makedirs(d3)
        base3 = {
            "win_ns": {lab: (lambda rep, m=m: 10000 * m) for lab, m in
                       (("sefer_on", 12), ("mi", 10), ("sefer_off", 10),
                        ("sefer_off_control", 10))},
            "rss_kib": {"sefer_on": lambda rep: 102400,
                        "sefer_off": lambda rep: 102400,
                        "sefer_off_control": lambda rep: 102400,
                        "mi": lambda rep: 51200},
            "clean_ns": {"sefer": lambda rep: 1.0, "mi": lambda rep: 1.0},
            "on_route_diff": lambda rep: True,
        }
        _write_fixture(d3, scen, base3)
        st3 = run_reduce(scen, d3)  # must NOT raise
        assert st3["route_changed_reps"] == REPS
        assert all(st3["route_changed"][r] for r in range(1, REPS + 1))
        assert st3["risks"] == 0  # RSS equal; UNKNOWN must come from routes
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_reduce(argparse.Namespace(scenario=scen, out_dir=d3))
        out3 = buf.getvalue()
        assert "verdict: UNKNOWN" in out3, out3[-400:]
        assert f"reps with materially changed route = {REPS}/{REPS}" in out3
        assert "flush_event_fingerprint 0x0102030405060708 != 0x1112030405060708" in out3
        oks.append("route-diff fixture: OFF/ON flush-event fingerprint/count "
                   "and class vectors differ -> reduce succeeds, all "
                   f"{REPS}/{REPS} reps route_changed, ON/mi verdict UNKNOWN "
                   "(not Failure), raw differences printed")

        # ON>OFF RSS fixture (task #410 second pass): ON peak_rss exceeds
        # OFF by >10% and >64 MiB (mirroring the real ~256 MiB ON arm-time
        # Vec at grow64 scale 1). Under the old OFF/ON-directional guard
        # this produced ratio = OFF/ON < 1 and delta < 0 -> NO risk; the
        # direction-agnostic rule must flag EVERY rep as a RISK and force
        # the ON/mi verdict to UNKNOWN.
        d4 = os.path.join(tmp, "onhigher")
        os.makedirs(d4)
        base4 = {
            "win_ns": {lab: (lambda rep, m=m: 10000 * m) for lab, m in
                       (("sefer_on", 10), ("mi", 10), ("sefer_off", 10),
                        ("sefer_off_control", 10))},
            "rss_kib": {"sefer_on": lambda rep: 262144,   # 256 MiB
                        "sefer_off": lambda rep: 131072,  # 128 MiB
                        "sefer_off_control": lambda rep: 131072,
                        "mi": lambda rep: 51200},
            "clean_ns": {"sefer": lambda rep: 1.0, "mi": lambda rep: 1.0},
        }
        _write_fixture(d4, scen, base4)
        st4 = run_reduce(scen, d4)
        assert all(abs(r - 2.0) < 1e-12 for r in st4["rss_ratios"])
        assert all(d == "ON>OFF" for d in st4["rss_directions"])
        assert st4["risks"] == REPS  # ON/OFF = 2.0 > 1.10; delta = 128 MiB > 64 MiB
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_reduce(argparse.Namespace(scenario=scen, out_dir=d4))
        out4 = buf.getvalue()
        assert "verdict: UNKNOWN" in out4, out4[-400:]
        assert "direction ON>OFF" in out4
        assert "numerator 268435456 bytes, denominator 134217728 bytes" in out4
        oks.append(f"ON>OFF fixture: ON peak_rss = 256 MiB vs OFF = "
                   f"128 MiB -> all {REPS}/{REPS} reps flagged RISK "
                   "direction ON>OFF (missed by the old OFF/ON-directional "
                   "guard) and ON/mi verdict UNKNOWN")

        # negative controls (each must Fail with the right cause)

        negs: list[str] = []

        def tamper(name, fname, mut=None, raw=None, remove=False):
            # Copy the good fixture, corrupt/remove one file, expect failure.
            d = os.path.join(tmp, name)
            shutil.copytree(d1, d)
            p = os.path.join(d, fname)
            if remove:
                os.remove(p)
            elif raw is not None:
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(raw)
            else:
                rec = _load(p, "x")
                if mut is not None:
                    mut(rec)
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump(rec, fh)
            _expect_fail(d, scen, negs, name)
            return d

        win = f"rec_win_{scen}_"
        clean = f"rec_clean_{scen}_"
        judge = f"judge_{scen}_"
        tamper("neg-missing", f"{win}sefer_off_rep20.json", remove=True)
        tamper("neg-checksum", f"{win}sefer_on_rep5.json",
               lambda r: r.update(checksum="tampered"))
        tamper("neg-seed", f"{win}mi_rep5.json", lambda r: r.update(seed=8))
        tamper("neg-on-real", f"{win}sefer_on_rep3.json",
               lambda r: r["flush_ablation"].update(real_flush_calls=4))
        tamper("neg-off-div", f"{win}sefer_off_rep3.json",
               lambda r: r["flush_ablation"].update(diverted_calls=4))
        tamper("neg-replay", f"{win}sefer_on_rep2.json",
               lambda r: r["flush_ablation"].update(replayed=999))
        tamper("neg-clsum", f"{win}sefer_off_rep2.json",
               lambda r: r["flush_ablation"]["flush_calls_by_class"]
               .__setitem__(0, r["flush_ablation"]["flush_calls_by_class"][0] + 1))
        tamper("neg-fp", f"{win}sefer_off_rep4.json",
               lambda r: r["flush_ablation"]
               .update(free_order_fingerprint="0xdeadbeefdeadbeef"))
        tamper("neg-arrlen", f"{win}sefer_on_rep1.json",
               lambda r: r["flush_ablation"]["flush_calls_by_class"].append(0))
        tamper("neg-fpfmt", f"{win}sefer_off_control_rep1.json",
               lambda r: r["flush_ablation"]
               .update(free_order_fingerprint="not-hex"))
        tamper("neg-scope", f"{win}sefer_on_rep6.json",
               lambda r: r["flush_ablation"].update(counter_scope="whole_run"))
        tamper("neg-mifa", f"{win}mi_rep1.json",
               lambda r: r.update(flush_ablation={}))
        tamper("neg-cleanfa", f"{clean}sefer_rep2.json",
               lambda r: r.update(flush_ablation=None))
        tamper("neg-dupkey", f"{win}sefer_on_rep1.json",
               raw='{"rep": 1, "rep": 2, "scenario": "%s"}' % scen)
        tamper("neg-calls2", f"callgrind_{scen}_sefer_on_rep1.out",
               raw=SYNTH_CG.format(scenario=scen, marker_ir=600_000,
                                   rest_ir=400_000, total=1_000_000)
               .replace("calls=1 100", "calls=2 100"))
        tamper("neg-scale", f"{judge}sefer_on_rep2.json",
               lambda r: r.pop("scale"))
        tamper("neg-slotarm", f"{win}sefer_on_rep1.json",
               lambda r: r.update(slot_arm="sefer"))
        tamper("neg-faults", f"{win}sefer_on_rep7.json",
               lambda r: r.update(faults=-3))
        tamper("neg-faults-missing", f"{win}mi_rep7.json",
               lambda r: r.pop("faults"))
        tamper("neg-pdflt", f"{win}sefer_off_rep5.json",
               lambda r: r["phase_deltas"]["phases"][0]["deltas"]
               .__setitem__("minflt", -1))
        tamper("neg-pdshape", f"{win}sefer_on_rep5.json",
               lambda r: r["phase_deltas"]["phases"][1].update(deltas="x"))
        tamper("neg-nopd", f"{win}sefer_on_rep4.json",
               lambda r: r.pop("phase_deltas"))
        tamper("neg-pdscen", f"{win}mi_rep4.json",
               lambda r: r["phase_deltas"].update(scenario="wild"))
        tamper("neg-cleanpd", f"{clean}mi_rep3.json",
               lambda r: r.update(phase_deltas={"scenario": scen, "phases": []}))
        # P395 §5.1.1 identity mismatch (checked in the Callgrind loop)
        d17 = tamper("neg-identity", f"{judge}sefer_off_rep1.json",
                     lambda r: r["free_interval_counters"]["slow_path"]
                     .__setitem__("slow_find_segment_calls", 7))
        try:
            run_reduce(scen, d17)
            raise Fail("P395 identity mismatch control did not fail")
        except Fail as e:
            if "identity" not in str(e):
                raise
        oks.extend(negs)
        oks.append("P395 identity mismatch: OK")

        print("P427 selftest PASS — synthetic fixture only, no measurements, "
              "no binaries:")
        for line in oks:
            print(f"  - {line}")
        return 0
    finally:
        if not workdir:
            shutil.rmtree(tmp, ignore_errors=True)


# --- CLI ------------------------------------------------------------------

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reduce", help="validate raw records; print ALL "
                       "decision statistics (fail closed)")
    r.add_argument("--scenario", required=True)
    r.add_argument("--out-dir", required=True)
    r.set_defaults(func=cmd_reduce)
    s = sub.add_parser("selftest", help="synthetic-fixture selftest")
    s.add_argument("workdir", nargs="?", default=None)
    s.set_defaults(func=lambda a: run_selftest(a.workdir))
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
