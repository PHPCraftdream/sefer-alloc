#!/usr/bin/env python3
"""P426 free-interval Callgrind slot: digest/oracle tool, fail-closed.

Task #401 / P426 (design: docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md;
slot: docs/perf/p426/p426_slot.yml). Stdlib only; run with `python -B -I`.
The strict raw-Callgrind parser and the INDEPENDENT toggle-window oracle
(call-graph reachability via calls>0 records, self-sum vs summary/totals,
marker inclusive vs total, calls=0-with-positive-inclusive,
sanity Ir bound) live in the companion module `p426_callgrind.py`; the
selftest lives in `p426_selftest.py` (same directory; imported here).

Subcommands:
  parse       --marker NAME FILE
              Parse ONE profile and run the full window oracle. Fails closed
              unless the header declares Ir and a REQUIRED, non-conflicting
              summary:/totals:, the marker symbol matches exactly ONE
              distinct (object, fn name) key with aggregated EXPLICIT
              `calls=<n> <exact-position-list>` records totalling 1 (the
              exact target position list is REQUIRED on every explicit
              `calls=` record; a bare cfn= with no calls=
              line contributes nothing; records aggregate across parent
              contexts) and self Ir > 0, every positive-self-Ir function is
              the marker or
              reachable from it through calls>0 records, self-Ir sum ==
              collected total Ir, the calls=0-implies-zero-inclusive check,
              and the REAL-profile sanity Ir bound
              (10^5..10^12) holds. The synthetic-fixture creator exception
              is NEVER applied here (allow_synthetic=False): reserved
              synthetic creators fail. Prints the per-function self-Ir
              table and totals (units: Ir = instruction count, calls =
              integer calls; NEVER time/ns).
  digest      --scenario S --scale 0.125 --order FILE --out-dir DIR
              Runs `parse` semantics (REAL-profile sanity bound; the
              synthetic exception is never applied by this subcommand) on
              the four profiles of ONE job (arms sefer/mi x reps 1/2;
              rotation from the order FILE or filename parity), plus the
              same-window judge diagnostic JSON
              (DIR/judge_<S>_<arm>_rep<N>.json) in its ACTUAL nested form
              `free_interval_counters: {slow_path: {13 P371 keys},
              flush_lookup: {7 keys}, exact scope}`. Enforces (P426 design §5):
                - sefer: the exact same-window identity
                  slow_find_segment_calls +
                  slow_find_impl_forced_rescue_calls == cg_impl_calls
                  (P395 §5.1.1 / P371), where cg_impl_calls counts ONLY
                  MARKER-WINDOW explicit `calls=<n> <positions>` records
                  (caller = marker or reachable
                  from it; a bare `cfn=` with no `calls=` line is the
                  format's implicit 1 and counts NOTHING here) and ABSENCE
                  MAPS TO ZERO: a lack of an explicit
                  `calls=` record for `find_segment_with_free_impl` inside
                  the confirmed marker window means cg_impl_calls = 0 —
                  there is NO mandatory-presence requirement, and a record
                  from a parent OUTSIDE the marker context never
                  contributes. This covers the ZERO case: 0 + 0 == 0
                  PASSES on a confirmed window (also with no window impl
                  record at all), a nonzero delta with 0 window calls (and
                  the reverse) FAILS
                - mi: all 13 slow_path AND all 7 flush_lookup counters null,
                  zero window impl calls (symbol may be absent)
                - exact counters scope; exact counter key sets; non-bool
                  non-negative integer values (nulls for mi)
                - exact P421 phase_deltas source shape `{"scenario": ...,
                  "phases": [{"label": ...}, ...]}`; scenario must match the
                  record and the label sequence must equal the exact P421
                  sequence per scenario; no duplicate JSON keys; window and
                  marker Ir > 0.
              Reports self-Ir by (object, function) across arms/reps (the
              same name in two objects is never overwritten; the table sum
              is asserted equal to the collected total for every profiled
              arm/rep), total Ir, impl
              call counts, the same-window counters, and the PAIRED
              statistics: every per-rep window ratio sefer/mi (each pair
              printed), then the median of the per-rep paired ratios —
              UNITLESS (Ir / Ir). Ir is an instruction count, NOT time; all
              arms/reps come from ONE job on ONE host and are never pooled.
              NO per-op normalization is claimed: the root `ops` field is
              the judge's TOTAL scenario alloc/free/realloc operation count
              (context only), NOT a free-window operation count, and is
              never a division denominator (design §6). Introduces NO new
              GO/NO-GO numeric threshold (design §9).
  reduce-clean --scenario S --out-dir DIR
              Validates the clean paired series of THIS job (exactly 20
              rotated sefer/mi pairs, scale 1, one host per job; never
              pooled) and prints each rep's (rep, ratio) pair — the rep link
              is NEVER lost: ratios are sorted ONLY on a copy to compute the
              median statistic. Prints per-rep sefer/mi ratios of ns_per_op
              (unitless ratio; numerator = sefer ns_per_op, denominator =
              mi ns_per_op). NO threshold is applied here; the P425 §10
              / P380 §7 bounds govern a LATER runtime candidate only.
  selftest    [WORKDIR]
              Implemented in `p426_selftest.py`. Runs the committed
              SYNTHETIC FORMAT fixtures (docs/perf/p426/fixture/ —
              synthetic, not measurements; deliberately DIFFERENT
              repetitions, never a copied profile) through digest positives
              with EXACT expected values, hex/relative-position and
              plain-name parse positives, the zero P395 §5.1.1 identity
              positive (marker-window scoped; NO impl record — absence
              maps to zero), the function-name-collision regression
              (same name in two objects), unknown header-key / body-tag
              skip controls, compressed-id and `cob=`
              grammar controls (a first-occurrence `cfn=(id) name` binds
              the id; a later bare `fn=(id)` selects it; conflicting
              rebinding in the shared fn/cfn namespace fails; `cob=` is
              the CALLEE object context of the next call record and is
              consumed by it; fn/cfn share one id namespace, ob/cob the
              object namespace; cost lines may omit trailing zero event
              counters), a READ-ONLY real-profile grammar smoke that
              parses the committed P380
              `docs/perf/p380/results/profile/cg/growmix-sefer.out.gz`
              through parse_callgrind only (stdlib gzip; the P426
              marker/sanity oracle is NOT applied; NOT a measurement), the
              clean reducer on 20
              synthetic paired rows written in scrambled rep order with a
              DELIBERATELY NONMONOTONIC exact per-rep mapping (printed
              `rep -> ratio` pairs and the exact median are both asserted;
              a mislabeled-rep control verifies different output and a
              rep-field mismatch is rejected), and negative controls
              (missing/ambiguous marker, explicit marker `calls=` absent,
              malformed `calls=garbage`, `calls=1` with no target position
              list, calls=2, two complete marker call
              records aggregating to calls=2, pending duplicate calls=,
              pending EOF, malformed position, signed event tokens, zero
              collected Ir, nonzero delta against an absent window impl
              record, impl calls=1 record OUTSIDE the marker context with
              nonzero deltas, bare `cfn=<impl>` with no `calls=` line
              (explicit-records-only impl accounting: maps to zero),
              positive caller self cost, positive
              unreachable cost, sum mismatch, inclusive mismatch,
              calls=0-with-positive-inclusive, summary/totals
              absent/conflicting/duplicate, real bound with a
              `not-synthetic` creator, synthetic Ir > 10^12 with the
              selftest exception, both identity mismatch directions,
              unknown event unit, duplicate JSON key, wrong counters scope,
              omitted scale, wrong phase_deltas shape/sequence/scenario,
              bool counter, swapped clean pair, rep-field mismatch,
              conflicting fn=/cfn= compressed-id rebinding). The
              selftest is the ONLY path allowed to pass
              allow_synthetic=True to the oracle; the exact reserved
              synthetic creator constant applies ONLY there. All transient
              state lives in a temp directory (default: system temp) —
              never in .rush/ or the repo root.

Fail-closed: every deviation exits nonzero. Units are preserved explicitly:
Ir = instruction count (Callgrind on an instrumented diagnostic build at
scale 0.125), calls = integer call counts. The root judge `ops` field is the
total scenario alloc/free/realloc operation count — CONTEXT ONLY, never a
free-window op count and never a normalization denominator. Ratios of paired
same-window Ir values (and of paired ns_per_op values) are UNITLESS. None of
these is elapsed time, hardware cycles, cache/TLB events, or comparable to
the clean scale-1 series (P426 design §7).
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from p426_callgrind import (  # noqa: E402
    IMPL_SUBSTR,
    MARKER_PREFIX,
    Fail,
    check_window,
    impl_window,
    parse_callgrind,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE_DIR = os.path.join(HERE, "fixture")

# The 13 P371 slow-path counters, exact names/order as emitted by the judge
# (examples/g1_wild_judge/slow_path_diag.rs counters_json). Index 0 is
# slow_find_segment_calls, index 12 slow_find_impl_forced_rescue_calls.
SLOW_COUNTERS = [
    "slow_find_segment_calls",
    "slow_cursor_hits",
    "slow_cursor_misses",
    "slow_cursor_hit_alloc_completed",
    "slow_cursor_hit_refill_completed",
    "slow_cursor_hit_followed_by_discovery",
    "slow_cursor_miss_then_discovery_scalar",
    "slow_cursor_miss_then_discovery_magazine",
    "slow_cursor_miss_short_refill",
    "slow_cursor_miss_scalar_error_propagated",
    "slow_no_cursor_then_discovery_scalar",
    "slow_no_cursor_then_discovery_magazine",
    "slow_find_impl_forced_rescue_calls",
]

FLUSH_COUNTERS = [
    "flush_canonical_calls",
    "flush_memo_misses",
    "flush_own_cache_misses",
    "flush_bank_probe_calls",
    "flush_bank_probe_hits",
    "flush_hash_find_bank_probe",
    "flush_hash_find_fallback",
]

# Exact scope string the judge must emit in every diagnostic record
# (deltas bracketed strictly inside the Callgrind marker, taken after the
# P421 start-boundary mark).
COUNTERS_SCOPE = "within_callgrind_free_marker_after_p421_start_boundary_mark"

# Exact P421 phase_deltas source label sequence per scenario (order matters).
PHASE_LABELS = {
    "growmix": ["fill_complete", "free_complete", "window_end"],
    "grow64": ["post_last_allocation", "post_last_free", "window_end"],
}


# ---------------------------------------------------------------------------
# Strict JSON (duplicate keys are an error — never last-wins)
# ---------------------------------------------------------------------------

def _no_dup_pairs(pairs):
    seen = set()
    for k, _v in pairs:
        if k in seen:
            raise Fail(f"duplicate JSON key: {k}")
        seen.add(k)
    return dict(pairs)


def strict_json_loads(text: str, what: str):
    try:
        return json.loads(text, object_pairs_hook=_no_dup_pairs)
    except json.JSONDecodeError as e:
        raise Fail(f"{what}: not valid JSON: {e}") from None


# ---------------------------------------------------------------------------
# Judge diagnostic JSON side
# ---------------------------------------------------------------------------

def load_judge(path: str, scenario: str, arm: str, rep: int, scale: str):
    with open(path, "r", encoding="utf-8") as fh:
        rec = strict_json_loads(fh.read(), path)
    if not isinstance(rec, dict):
        raise Fail(f"{path}: record is not a JSON object")
    if rec.get("scenario") != scenario:
        raise Fail(f"{path}: scenario mismatch: {rec.get('scenario')!r}")
    if rec.get("arm") != arm:
        raise Fail(f"{path}: arm mismatch: {rec.get('arm')!r}")
    if rec.get("rep") != rep:
        raise Fail(f"{path}: rep mismatch: {rec.get('rep')!r}")
    rscale = rec.get("scale")
    if rscale is None:
        raise Fail(f"{path}: scale field missing (scale is REQUIRED, "
                   "never omitted)")
    if float(rscale) != float(scale):
        raise Fail(f"{path}: scale mismatch: {rscale!r} != {scale}")
    counters = rec.get("free_interval_counters")
    if not isinstance(counters, dict):
        raise Fail(f"{path}: missing free_interval_counters object")
    check_counters(rec, counters, arm, scenario, path)
    ops = rec.get("ops")
    if not isinstance(ops, int) or isinstance(ops, bool) or ops <= 0:
        raise Fail(
            f"{path}: root scenario ops missing or invalid ({ops!r}); this "
            "is the judge's TOTAL scenario alloc/free/realloc operation "
            "count — context only, NEVER interpreted as a free-window op "
            "count and never used for per-op normalization"
        )
    return rec, counters, ops


def _phase_labels(rec, path: str) -> list[str]:
    """Validate phase_deltas in its ACTUAL judge/source shape
    `{"scenario": "...", "phases": [{"label": "..."}, ...]}`
    (examples/g1_wild_judge/phase_diag.rs finish_json) and return the
    labels in order. The embedded scenario must match the record's
    scenario; phases must be a list of objects each carrying a NONEMPTY
    string `label`. A bare dict is NOT the source shape and fails."""
    pd = rec.get("phase_deltas")
    if not isinstance(pd, dict):
        raise Fail(
            f"{path}: phase_deltas missing or not an object (expected the "
            "P421 source shape {scenario, phases: [{label}, ...]})"
        )
    if pd.get("scenario") != rec.get("scenario"):
        raise Fail(
            f"{path}: phase_deltas scenario {pd.get('scenario')!r} != "
            f"record scenario {rec.get('scenario')!r}"
        )
    phases = pd.get("phases")
    if not isinstance(phases, list):
        raise Fail(f"{path}: phase_deltas.phases missing or not a list")
    labels: list[str] = []
    for i, ph in enumerate(phases):
        if not isinstance(ph, dict):
            raise Fail(f"{path}: phase_deltas.phases[{i}] is not an object")
        lab = ph.get("label")
        if not isinstance(lab, str) or not lab:
            raise Fail(
                f"{path}: phase_deltas.phases[{i}].label missing, empty, "
                f"or not a string ({lab!r})"
            )
        labels.append(lab)
    return labels


def _counter_value(val, name: str, path: str, arm: str):
    if arm == "mi":
        if val is not None:
            raise Fail(
                f"{path}: mi counter {name} must be null (non-Sefer arm), "
                f"got {val!r}"
            )
        return None
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise Fail(
            f"{path}: counter {name} must be an actual non-bool, "
            f"non-negative integer, got {val!r}"
        )
    return val


def check_counters(rec, counters, arm: str, scenario: str, path: str) -> None:
    """Nested free_interval_counters validation: exact slow_path/flush_lookup
    key sets, exact scope, exact P421 phase_deltas label sequence."""
    if set(counters.keys()) != {"slow_path", "flush_lookup", "scope"}:
        raise Fail(
            f"{path}: free_interval_counters keys must be exactly "
            f"{{slow_path, flush_lookup, scope}}, got {sorted(counters.keys())}"
        )
    if counters["scope"] != COUNTERS_SCOPE:
        raise Fail(
            f"{path}: wrong counters scope: {counters['scope']!r} != "
            f"{COUNTERS_SCOPE!r}"
        )
    slow = counters["slow_path"]
    flush = counters["flush_lookup"]
    if not isinstance(slow, dict) or not isinstance(flush, dict):
        raise Fail(f"{path}: slow_path/flush_lookup must be JSON objects")
    if set(slow.keys()) != set(SLOW_COUNTERS):
        raise Fail(
            f"{path}: slow_path keys must be exactly the 13 P371 counters; "
            f"missing={sorted(set(SLOW_COUNTERS) - set(slow.keys()))} "
            f"extra={sorted(set(slow.keys()) - set(SLOW_COUNTERS))}"
        )
    if set(flush.keys()) != set(FLUSH_COUNTERS):
        raise Fail(
            f"{path}: flush_lookup keys must be exactly the 7 flush "
            f"counters; missing={sorted(set(FLUSH_COUNTERS) - set(flush.keys()))} "
            f"extra={sorted(set(flush.keys()) - set(FLUSH_COUNTERS))}"
        )
    allow = arm
    for name in SLOW_COUNTERS:
        _counter_value(slow[name], f"slow_path.{name}", path, allow)
    for name in FLUSH_COUNTERS:
        _counter_value(flush[name], f"flush_lookup.{name}", path, allow)
    want = PHASE_LABELS.get(scenario)
    if want is None:
        raise Fail(f"{path}: unknown scenario {scenario!r}")
    got = _phase_labels(rec, path)
    if got != want:
        raise Fail(
            f"{path}: phase_deltas label sequence {got} != exact P421 "
            f"sequence {want} for {scenario}"
        )


def check_arm(profile, counters, arm: str, mkey: str, label: str) -> None:
    """Same-window identity / null rules (P426 design §5 items 5-6).

    The impl call count is computed MARKER-WINDOW-ONLY (call records whose
    caller is the marker or reachable from it). ABSENCE MAPS TO ZERO: a
    lack of a `calls=` record for `find_segment_with_free_impl` inside the
    confirmed marker window means cg_impl_calls = 0 — there is NO
    mandatory-presence requirement. The P395 §5.1.1 identity
    `find_calls_delta + rescue_delta == cg_impl_calls` is checked on BOTH
    sides regardless of record presence and covers the zero case: with a
    window confirmed by the independent oracle, 0 + 0 == 0 PASSES (also
    when the impl symbol has no window call record at all); a nonzero
    delta with 0 window `calls=` (or zero deltas against nonzero window
    calls) FAILS. An impl record from a parent OUTSIDE the marker context
    never contributes calls."""
    _present, cg_impl = impl_window(profile, mkey)
    slow = counters["slow_path"]
    find = slow.get("slow_find_segment_calls")
    rescue = slow.get("slow_find_impl_forced_rescue_calls")
    if arm == "sefer":
        if find + rescue != cg_impl:
            raise Fail(
                f"{label}: same-window identity FAILS (P395 §5.1.1): "
                f"find_calls {find} + rescue_calls {rescue} != "
                f"cg_impl_calls {cg_impl}"
            )
    else:  # mi: same marker, all Sefer counters null, zero impl calls
        if cg_impl != 0:
            raise Fail(f"{label}: mi profile has {cg_impl} Sefer impl calls")


# ---------------------------------------------------------------------------
# Digest
# ---------------------------------------------------------------------------

def run_digest(scenario: str, scale: str, outdir: str, order_arg,
               allow_synthetic: bool = False) -> dict:
    """Validate one job's four profiles + judge records; return the paired
    series (exact values, for printing and for selftest assertions).

    allow_synthetic=True is the SELFTEST path only (committed synthetic
    fixtures); CLI digest never passes it, so any user-supplied file gets
    the real 10^5..10^12 sanity bound."""
    order = os.path.join(outdir, "diag_order.txt")
    if order_arg and os.path.isfile(order_arg):
        order = order_arg
    leader = {}
    if os.path.isfile(order):
        with open(order, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) == 2:
                    leader[parts[0]] = parts[1]
    marker = f"{MARKER_PREFIX}{scenario}_interval"

    per_arm_total: dict[str, list[int]] = {"sefer": [], "mi": []}
    fn_self: dict[tuple, dict[str, int]] = {}   # (object, fn) -> slot -> Ir
    slot_table_sum: dict[str, int] = {}
    scenario_ops: int | None = None
    lines_out: list[str] = []

    for rep in (1, 2):
        for arm in ("sefer", "mi"):
            if leader and leader.get(str(rep)) not in (None, "sefer", "mi"):
                raise Fail(f"diag_order.txt rep {rep}: invalid leader "
                           f"{leader.get(str(rep))!r}")
            cgp = os.path.join(outdir, f"callgrind_{scenario}_{arm}_rep{rep}.out")
            jjs = os.path.join(outdir, f"judge_{scenario}_{arm}_rep{rep}.json")
            label = f"{scenario}/{arm}/rep{rep}"
            if not os.path.isfile(cgp):
                raise Fail(f"{label}: missing Callgrind output {cgp}")
            if not os.path.isfile(jjs):
                raise Fail(f"{label}: missing judge JSON {jjs}")
            prof = parse_callgrind(cgp)
            mkey = check_window(prof, marker, label, allow_synthetic)
            rec, counters, ops = load_judge(jjs, scenario, arm, rep, scale)
            check_arm(prof, counters, arm, mkey, label)
            if scenario_ops is not None and rec["ops"] != scenario_ops:
                raise Fail(
                    f"root scenario ops disagree across arms/reps: "
                    f"{sorted({scenario_ops, rec['ops']})}"
                )
            scenario_ops = rec["ops"]
            per_arm_total[arm].append(prof.total_ir)
            impl_present, impl_n = impl_window(prof, mkey)
            # Self-Ir table keyed by (object, fn name): the same function
            # NAME in two objects is NEVER overwritten or merged.
            for fn, ir in prof.self_ir.items():
                fn_self.setdefault(fn, {})[f"{arm}{rep}"] = ir
            # Runtime accounting must audit the DIGEST table actually
            # accumulated and printed (fn_self), not the parser's own
            # per-file sum — otherwise a table-mutation bug would pass.
            slot_table_sum[f"{arm}{rep}"] = sum(
                cells.get(f"{arm}{rep}", 0) for cells in fn_self.values())
            # Table accounting: the sum of the printed/self-table entries
            # for this arm/rep must equal the collected total Ir.
            if slot_table_sum[f"{arm}{rep}"] != prof.total_ir:
                raise Fail(
                    f"{label}: self-Ir table accounting broken: table sum "
                    f"{slot_table_sum[f'{arm}{rep}']} != total Ir "
                    f"{prof.total_ir}"
                )
            lines_out.append(
                f"{label}: total Ir={prof.total_ir} "
                f"self-Ir sum={prof.total_self_ir} impl calls={impl_n} "
                f"impl_symbol_in_window_call_records={impl_present} "
                "(units: Ir=instructions, calls=integers)"
            )

    if scenario_ops is None:
        raise Fail("no judge records read; root scenario ops unavailable")

    # PAIRED statistics: one ratio per rep, computed from the paired
    # sefer/mi window totals of THAT rep (same job, same host, same scale;
    # never pooled). The median is the median OF THE PAIRED RATIOS —
    # exactly named, UNITLESS (Ir / Ir).
    pairs = list(zip(per_arm_total["sefer"], per_arm_total["mi"]))
    ratios = [s / m for s, m in pairs]
    median_ratio = statistics.median(ratios)
    return {
        "lines_out": lines_out,
        "fn_self": fn_self,
        "pairs": pairs,
        "ratios": ratios,
        "median_ratio": median_ratio,
        "ops": scenario_ops,
    }


def cmd_digest(args) -> int:
    # allow_synthetic is set ONLY by the selftest path (see p426_selftest.py);
    # CLI digest always applies the real-profile sanity bound.
    res = run_digest(args.scenario, args.scale, args.out_dir, args.order,
                     allow_synthetic=getattr(args, "allow_synthetic", False))
    print("\n".join(res["lines_out"]))
    print("\nself-Ir by (object, function) inside the collection window (Ir "
          "= instruction count, NOT time; arms/reps of ONE job on ONE host, "
          "never pooled; same function NAME in distinct objects stays "
          "distinct and is never overwritten):")
    name_objs: dict[str, set] = {}
    for (obj, fn) in res["fn_self"]:
        name_objs.setdefault(fn, set()).add(obj)
    for key in sorted(res["fn_self"],
                      key=lambda k: -sum(res["fn_self"][k].values())):
        obj, fn = key
        cells = " ".join(f"{k}={v}"
                         for k, v in sorted(res["fn_self"][key].items()))
        shown = f"{fn} (ob={obj})" if len(name_objs[fn]) > 1 else fn
        print(f"  {shown}: {cells} (Ir)")
    for (rep, (s, m)), r in zip(enumerate(res["pairs"], 1), res["ratios"]):
        print(f"pair rep{rep}: sefer {s} Ir / mi {m} Ir = {r:.6f} (UNITLESS; "
              "Ir is an instruction count, NOT time; one host, one job)")
    print(f"statistic: MEDIAN of the per-rep paired window-Ir ratios "
          f"sefer/mi = {res['median_ratio']:.6f} "
          f"({len(res['ratios'])} pairs, UNITLESS; numerator = sefer window "
          "Ir, denominator = mi window Ir; Ir NOT time, one host/job, "
          "never pooled)")
    print(f"root scenario ops (CONTEXT ONLY: judge TOTAL scenario "
          f"alloc/free/realloc operation count, NOT a free-window op "
          f"count, NOT a normalization denominator) = {res['ops']}")
    print("NOT time, NOT cycles/cache/TLB; instrumented diagnostic build at "
          f"scale {args.scale}. NO per-op (Ir/op) normalization is computed: the "
          "window is the Callgrind toggle interval, and the number of free "
          "operations inside it is NOT measured by this slot. No GO/NO-GO "
          "numeric threshold is applied here.")
    return 0


# ---------------------------------------------------------------------------
# Clean series reducer (no thresholds; rep linkage NEVER lost)
# ---------------------------------------------------------------------------

def run_reduce_clean(scenario: str, outdir: str) -> list[tuple[int, float]]:
    """Validate one job's 20 clean pairs; return [(rep, ratio), ...] in rep
    order (ratios are sorted ONLY on a copy, for the median)."""
    expected = {f"rec_clean_{scenario}_{arm}_rep{rep}.json"
                for rep in range(1, 21) for arm in ("sefer", "mi")}
    present = {n for n in os.listdir(outdir)
               if n.startswith(f"rec_clean_{scenario}_") and n.endswith(".json")}
    if present != expected:
        raise Fail(
            f"{outdir}: clean record set != exactly 40 expected records "
            f"(missing={sorted(expected - present)} "
            f"extras={sorted(present - expected)})"
        )
    rep_ratios: list[tuple[int, float]] = []
    for rep in range(1, 21):
        pair = {}
        checksums = {}
        for arm in ("sefer", "mi"):
            path = os.path.join(outdir, f"rec_clean_{scenario}_{arm}_rep{rep}.json")
            with open(path, "r", encoding="utf-8") as fh:
                rec = strict_json_loads(fh.read(), path)
            if rec.get("scenario") != scenario or rec.get("arm") != arm or rec.get("rep") != rep:
                raise Fail(f"{path}: scenario/arm/rep mismatch")
            if float(rec.get("scale", -1)) != 1.0:
                raise Fail(f"{path}: clean record not at scale 1")
            t = rec.get("ns_per_op")
            if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
                raise Fail(f"{path}: ns_per_op missing/invalid")
            ck = rec.get("checksum")
            if ck is None:
                raise Fail(f"{path}: checksum missing (P418 precedent: "
                           "each record carries the judge checksum)")
            pair[arm] = float(t)
            checksums[arm] = ck
        # P418 precedent: same workload inside a pair — the judge checksum
        # must agree between the sefer and mi records of THIS rep.
        if checksums["sefer"] != checksums["mi"]:
            raise Fail(
                f"rep{rep}: checksum mismatch inside the pair "
                f"(sefer {checksums['sefer']!r} vs mi {checksums['mi']!r})"
            )
        rep_ratios.append((rep, pair["sefer"] / pair["mi"]))
    return rep_ratios


def cmd_reduce_clean(args) -> int:
    rep_ratios = run_reduce_clean(args.scenario, args.out_dir)
    ratios = sorted(r for _rep, r in rep_ratios)  # copy; rep link kept above
    median = statistics.median(ratios)
    for rep, r in rep_ratios:
        print(f"clean rep{rep}: sefer/mi ns_per_op ratio = {r:.6f} "
              "(UNITLESS; numerator = sefer ns_per_op, denominator = mi "
              "ns_per_op, scale 1)")
    print(f"clean median sefer/mi ns_per_op ratio = {median:.6f} "
          f"(median of {len(ratios)} paired per-rep ratios, scale 1, one "
          "host, never pooled; NO threshold applied — P425 §10 / P380 §7 "
          "govern a later candidate)")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("parse")
    p.add_argument("--marker", required=True)
    p.add_argument("file")
    p.set_defaults(fn=lambda a: _cmd_parse(a))

    p = sub.add_parser("digest")
    p.add_argument("--scenario", required=True)
    p.add_argument("--scale", required=True)
    p.add_argument("--order", default=None)
    p.add_argument("--out-dir", required=True)
    p.set_defaults(fn=cmd_digest)

    p = sub.add_parser("reduce-clean")
    p.add_argument("--scenario", required=True)
    p.add_argument("--out-dir", required=True)
    p.set_defaults(fn=cmd_reduce_clean)

    p = sub.add_parser("selftest")
    p.add_argument("workdir", nargs="?", default=None)
    p.set_defaults(fn=_cmd_selftest)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1


def _cmd_selftest(args) -> int:
    from p426_selftest import run_selftest
    return run_selftest(args.workdir)


def _cmd_parse(a) -> int:
    prof = parse_callgrind(a.file)
    mkey = check_window(prof, a.marker, a.file, allow_synthetic=False)
    print(f"OK {a.file}: marker={mkey[1]} calls=1 total Ir={prof.total_ir} "
          f"(Ir = instruction count, not time)")
    for fn, ir in sorted(prof.self_ir.items(), key=lambda kv: -kv[1]):
        print(f"  {fn[1]} (ob={fn[0]}): self Ir={ir}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
