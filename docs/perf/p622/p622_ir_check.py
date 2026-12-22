#!/usr/bin/env python3
"""P622 cold-path Ir check (design docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_
DESIGN.md section 3.1-d / section 2.4): parse two callgrind profiles (the
`sefer_carve0` Off arm and the `sefer_carve_cond` Conditional-observe arm),
compute the INCLUSIVE Ir of the WHOLE cold MAG-refill path per profile,
divide by each profile's eligible MAG-refill misses (from the corresponding
bench records), recompute the exact ratio

    ratio = (cond_cold_ir * carve0_eligible_misses)
          / (carve0_cold_ir * cond_eligible_misses)

as an exact Fraction and write the p622-ir-check JSON consumed by
`p622_slot_tools.py reduce`. `pass` is ratio <= 105/100 (the frozen
section 3.1-d threshold); a failed threshold is still a VALID measurement
(the file is written and the exit code is 0) - only malformed/missing input
fails with exit 1. Standard library only; run with `python -B -I -X utf8`.

Subcommands:
  check --carve0-callgrind F --cond-callgrind F --carve0-record F
        --cond-record F [--out OUT] [--synthetic]
  --selftest

Scope: the inclusive cold-refill-path Ir rooted at `refill_magazine_miss`
per eligible miss, NOT the self Ir of the predictor alone (the old
self-only denominator is near zero in the Off arm, so a self-only ratio
always exceeded the threshold regardless of the data). The required-symbol
composition is derived from `crates/core/sefer-registry/src/registry/
heap_core/alloc/hot.rs` in the slot build features `production internals
bench-internals carve-first alloc-decommit` (with `virgin-zero-skip` and
`batch-api` OFF, so `refill_magazine_miss` is the only cold MAG-refill
entry):

  - entry: `refill_magazine_miss` (`#[cold] #[inline(never)]`); the helpers
    `refill_magazine_slow`, `refill_magazine_slow_ordinary`,
    `finish_magazine_refill`, `refill_magazine_slots`, `depot_may_reload`
    and `depot_may_tick` are inlined into its frame (their cost is inside
    the inclusive entry Ir; outlined callees are added automatically via
    the callgrind call records, i.e. the `cfn=`/`calls=` call-record cost
    lines = callee-inclusive Ir);
  - both arms (under carve-first): `cond_miss_begin`
    (`#[cold] #[inline(never)]` `carve_cond_predictor::cond_miss_begin`,
    called at the miss entry);
  - Conditional arm only: `note_would_verdict` and
    `refill_magazine_slow_conditional_observe` (both `#[cold]
    #[inline(never)]`, executed only in Conditional mode).

Fail-closed required symbols: a required short name absent from a profile
(inlined away, wrong binary, truncated profile) FAILS - it is never
counted as zero - and an ambiguous (more than one distinct full name with
the same last `::` segment) match also fails.

The predictor's own SELF Ir is reported separately and descriptively only
(`predictor_scope`: self_ir_of_carve_cond_predictor_cold_symbols_
descriptive_only); it does not enter the ratio.
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "p622-ir-check"
THRESHOLD = Fraction(105, 100)
THRESHOLD_FLOAT = 1.05
SCOPE = "inclusive_cold_refill_path_ir_per_eligible_miss"
PREDICTOR_SCOPE = "self_ir_of_carve_cond_predictor_cold_symbols_descriptive_only"

ENTRY = "refill_magazine_miss"
REQUIRED_BOTH = ("refill_magazine_miss", "cond_miss_begin")
REQUIRED_COND = ("note_would_verdict", "refill_magazine_slow_conditional_observe")

# Descriptive-only predictor cold names (old frozen list; no fail-closed
# requirement on each - some branches may not execute).
COLD_NAMES = (
    "observe_refill_result",
    "note_reset",
    "clear_heap",
    "would_verdict",
    "note_would_verdict",
    "cond_miss_begin",
    "record_miss_outcome",
    "record_miss_reuse",
    "observe_served_refill",
    "record_miss_unclassified",
    "note_reset_if_conditional",
)
PREDICTOR_INFIX = "::carve_cond_predictor::"

_KNOWN_DIRECTIVES = (
    "ob=", "cob=", "fl=", "fi=", "fe=", "cfi=", "cfl=", "jcnd=", "jump=",
    "position:", "creator:", "version:", "cmd:", "pid:", "part:", "desc:",
    "summary:", "totals:",
)


class Fail(Exception):
    """Fail-closed input error."""


def fail(msg: str) -> None:
    raise Fail(msg)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


# ------------------------------------------------------------- callgrind
def _is_position_token(tok: str) -> bool:
    """Callgrind position token: `*`, `+N`, `-N`, decimal or hex digits."""
    if tok == "*":
        return True
    body = tok[1:] if tok[:1] in ("+", "-") else tok
    if not body:
        return False
    try:
        int(body, 10)
        return True
    except ValueError:
        try:
            int(body, 16)
            return True
        except ValueError:
            return False


def _compressed_name(line: str, tag: str, fn_ids: dict):
    """Parse `tag=(id) name` (define) / `tag=(id)` (reuse) / `tag=name`.

    Returns the resolved function name. The compressed-id namespace is
    shared between `fn=` and `cfn=`.
    """
    rest = line[len("%s=" % tag):]
    if rest.startswith("("):
        close = rest.find(")")
        if close < 0:
            fail("malformed %s line: %r" % (tag, line))
        ident = rest[1:close]
        name = rest[close + 1:].strip()
        if name:
            fn_ids[ident] = name
            return name
        if ident not in fn_ids:
            fail("compressed %s id referenced before definition: %r"
                 % (tag, line))
        return fn_ids[ident]
    name = rest.strip()
    if not name:
        fail("%s line without a name: %r" % (tag, line))
    return name


def parse_callgrind(text: str) -> dict:
    """Parse one callgrind raw profile into self / call / inclusive Ir.

    Returns {"self": {fn: int}, "call": {fn: int}, "inclusive": {fn: int}}
    where `self` is the function's own Ir, `call` sums the callee-INCLUSIVE
    Ir of its call records (the cost line immediately following `cfn=` /
    `calls=`), and `inclusive[fn] = self[fn] + call[fn]` (union of keys).

    Robust to: `events: Ir ...` with the Ir column NOT at index 0;
    compressed `fn=(id) name` definitions and `fn=(id)` reuse (the id
    namespace is shared with `cfn=`); a bare `cfn=` with no following cost
    line before the next `fn=`/`cfn=` contributes nothing; cost lines with
    fewer columns than events (missing trailing columns are zero). The self
    Ir total must equal the profile's own `summary:` when it has one. Fail-closed on CR bytes, a cost line before
    `events:`, an unknown `fn=(id)` reuse, a malformed `calls=`, an
    unrecognized non-cost line, or extra event columns.
    """
    if "\r" in text:
        fail("CR byte in callgrind profile")
    events = None
    ir_col = None
    n_pos = 1              # position columns per cost line (`positions:`)
    summary = None         # the profile's own Ir total
    current = None
    pending_call = False   # a `cfn=` was seen (cleared by fn=/cfn=)
    call_record = False    # a `calls=` marks the next cost line as a call
    self_ir: dict = {}
    call_ir: dict = {}
    fn_ids: dict = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("events:"):
            events = line[len("events:"):].split()
            if "Ir" not in events:
                fail("callgrind events line lacks an Ir column")
            ir_col = events.index("Ir")
            continue
        if line.startswith("positions:"):
            n_pos = len(line[len("positions:"):].split())
            if n_pos < 1:
                fail("malformed positions: line: %r" % line)
            continue
        if line.startswith("summary:"):
            toks = line[len("summary:"):].split()
            if ir_col is None or len(toks) <= ir_col \
                    or not toks[ir_col].isdigit():
                fail("malformed summary: line: %r" % line)
            summary = int(toks[ir_col])
            continue
        if line.startswith("fn="):
            current = _compressed_name(line, "fn", fn_ids)
            pending_call = False
            call_record = False
            continue
        if line.startswith("cfn="):
            _compressed_name(line, "cfn", fn_ids)  # validate; callee name unused
            pending_call = True
            continue
        if line.startswith("calls="):
            toks = line[len("calls="):].split()
            if not toks:
                fail("malformed calls= line: %r" % line)
            try:
                int(toks[0])
            except ValueError:
                fail("malformed calls= line (count not an integer): %r" % line)
            call_record = True
            continue
        parts = line.split()
        if _is_position_token(parts[0]):
            if ir_col is None or events is None:
                fail("cost line before an events: line: %r" % line)
            if current is None:
                fail("cost line before any fn= line: %r" % line)
            n_events = len(events)
            vals = parts[n_pos:]
            if len(parts) < n_pos or len(vals) > n_events:
                fail("cost line shape does not match positions/events: %r"
                     % line)
            if len(vals) <= ir_col:
                val = 0  # truncated trailing events count as zero
            else:
                try:
                    val = int(vals[ir_col])
                except ValueError:
                    fail("non-integer Ir cost in line: %r" % line)
            if pending_call or call_record:
                call_ir[current] = call_ir.get(current, 0) + val
            else:
                self_ir[current] = self_ir.get(current, 0) + val
            pending_call = False
            call_record = False
            continue
        if any(line.startswith(d) for d in _KNOWN_DIRECTIVES):
            continue
        fail("unrecognized callgrind line: %r" % line)
    if summary is not None and sum(self_ir.values()) != summary:
        fail("self Ir total %d != profile summary %d"
             % (sum(self_ir.values()), summary))
    inclusive = dict(self_ir)
    for fn, v in call_ir.items():
        inclusive[fn] = inclusive.get(fn, 0) + v
    return {"self": self_ir, "call": call_ir, "inclusive": inclusive}


def fn_short(full: str) -> str:
    return full.rsplit("::", 1)[-1]


def _match_required(profile: dict, short: str):
    """All distinct full names whose last `::` segment equals `short`.

    Fail-closed: 0 matches (absent -> never zero) or >1 (ambiguous) fail;
    the matched symbol must carry Ir > 0 in the profile.
    """
    matches = sorted({f for f in profile if fn_short(f) == short})
    if not matches:
        fail("expected cold-path symbol %r absent from callgrind profile "
             "(inlined, wrong build or truncated profile): fail-closed, "
             "not zero" % short)
    if len(matches) > 1:
        fail("ambiguous cold-path symbol %r: %d distinct full names in "
             "profile: %s" % (short, len(matches), ", ".join(matches)))
    name = matches[0]
    ir = profile.get(name, 0)
    if ir <= 0:
        fail("cold-path symbol %r has zero Ir in callgrind profile" % short)
    return name, ir


def cold_path_ir(profile: dict, required) -> tuple:
    """(inclusive_ir, full_entry_name, present_list) for the cold refill path.

    `inclusive_ir` is the entry's inclusive Ir (self + all
    callee-inclusive call records) - the entry must match exactly one
    distinct full name and must be > 0. Every other required short name is
    a fail-closed presence check (matched full name must carry Ir > 0).
    """
    present = []
    entry_name = None
    total = 0
    for short in required:
        name, ir = _match_required(profile, short)
        present.append(name)
        if short == ENTRY:
            entry_name = name
            total = ir
    return total, entry_name, present


def predictor_self_ir(profile: dict) -> int:
    """Descriptive: SELF Ir of `carve_cond_predictor::` cold symbols only."""
    total = 0
    for fn, ir in profile.get("self", {}).items():
        if PREDICTOR_INFIX in fn and fn_short(fn) in COLD_NAMES:
            total += ir
    return total


# ---------------------------------------------------------------- records
def load_record(path) -> dict:
    """One record JSON object, or a journal file with exactly one line."""
    text = Path(path).read_text(encoding="utf-8")
    if "\r" in text:
        fail("CR byte in record file")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) == 1:
        try:
            obj = json.loads(lines[0])
        except ValueError as exc:
            fail("record is not valid JSON: %s" % exc)
    else:
        fail("record file must hold exactly one JSON line, got %d"
             % len(lines))
    if not isinstance(obj, dict):
        fail("record is not a JSON object")
    return obj


def eligible_from_record(rec: dict, arm: str) -> int:
    """Eligible misses = sum of p622_d0 phase `eligible_misses`; cross-checked
    against `carve_cond_counters.carve_cond_eligible_misses` minus the
    baseline absolute eligible when the baseline is present."""
    if rec.get("arm") != arm:
        fail("record arm %r != expected %r" % (rec.get("arm"), arm))
    if rec.get("binary_mode") != "feature_on":
        fail("record binary_mode %r is not feature_on" % rec.get("binary_mode"))
    d0 = rec.get("p622_d0")
    if not isinstance(d0, dict):
        fail("record lacks a p622_d0 object")
    phases = d0.get("phases")
    if not isinstance(phases, list) or not phases:
        fail("record p622_d0.phases missing")
    eligible = 0
    for ph in phases:
        cc = ph.get("carve_cond") if isinstance(ph, dict) else None
        if not isinstance(cc, dict):
            fail("phase %r lacks a carve_cond object" % ph.get("label"))
        e = cc.get("eligible_misses")
        if not _is_int(e) or e < 0:
            fail("phase eligible_misses invalid: %r" % e)
        eligible += e
    if eligible <= 0:
        fail("eligible misses total is 0")
    counters = rec.get("carve_cond_counters")
    if isinstance(counters, dict) and _is_int(
            counters.get("carve_cond_eligible_misses")):
        absolute = counters["carve_cond_eligible_misses"]
        baseline = None
        base = d0.get("baseline")
        if isinstance(base, dict) and isinstance(base.get("carve_cond"), dict):
            baseline = base["carve_cond"].get("eligible_misses")
        expected = absolute - (baseline if _is_int(baseline) else 0)
        if expected != eligible:
            fail("eligible cross-check failed: absolute-minus-baseline %d "
                 "!= phase sum %d" % (expected, eligible))
    return eligible


# ------------------------------------------------------------------ check
def check(carve0_cg, cond_cg, carve0_rec, cond_rec) -> dict:
    r0 = load_record(carve0_rec)
    rc = load_record(cond_rec)
    for key in ("scenario", "seed", "scale", "ops", "checksum"):
        if r0.get(key) != rc.get(key):
            fail("records disagree on %s: %r vs %r" % (key, r0.get(key),
                                                       rc.get(key)))
    scen = r0.get("scenario")
    if not isinstance(scen, str) or not scen:
        fail("record scenario missing")
    p0 = parse_callgrind(Path(carve0_cg).read_text(encoding="utf-8"))
    pc = parse_callgrind(Path(cond_cg).read_text(encoding="utf-8"))
    ir0, sym0, _ = cold_path_ir(p0["inclusive"], REQUIRED_BOTH)
    irc, symc, _ = cold_path_ir(pc["inclusive"], REQUIRED_BOTH + REQUIRED_COND)
    e0 = eligible_from_record(r0, "sefer_carve0")
    ec = eligible_from_record(rc, "sefer_carve_cond")
    ratio = Fraction(irc * e0, ir0 * ec)
    return {
        "schema": SCHEMA,
        "synthetic": False,
        "scope": SCOPE,
        "cold_path_entry": ENTRY,
        "required_symbols_carve0": list(REQUIRED_BOTH),
        "required_symbols_cond": list(REQUIRED_BOTH + REQUIRED_COND),
        "scenario": scen,
        "seed": r0.get("seed"),
        "scale": r0.get("scale"),
        "ops": r0.get("ops"),
        "checksum": r0.get("checksum"),
        "carve0_cold_ir": ir0,
        "carve0_eligible_misses": e0,
        "cond_cold_ir": irc,
        "cond_eligible_misses": ec,
        "ratio": float(ratio),
        "ratio_exact": "%d/%d" % (ratio.numerator, ratio.denominator),
        "threshold": THRESHOLD_FLOAT,
        "pass": ratio <= THRESHOLD,
        "carve0_path_symbol": sym0,
        "cond_path_symbol": symc,
        "predictor_self_ir_carve0": predictor_self_ir(p0),
        "predictor_self_ir_cond": predictor_self_ir(pc),
        "predictor_self_ir_per_eligible_miss_carve0":
            predictor_self_ir(p0) / e0,
        "predictor_self_ir_per_eligible_miss_cond":
            predictor_self_ir(pc) / ec,
        "predictor_scope": PREDICTOR_SCOPE,
    }


# ------------------------------------------------------------------ CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="P622 cold-path Ir check (stdlib only).")
    ap.add_argument("cmd", nargs="?", default=None,
                    help="`check` or empty for --selftest usage")
    ap.add_argument("--carve0-callgrind")
    ap.add_argument("--cond-callgrind")
    ap.add_argument("--carve0-record")
    ap.add_argument("--cond-record")
    ap.add_argument("--out")
    ap.add_argument("--synthetic", action="store_true",
                    help="mark the result synthetic (fixtures only)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.cmd != "check":
        ap.error("expected subcommand `check` (or --selftest)")
    for req in ("carve0_callgrind", "cond_callgrind", "carve0_record",
                "cond_record"):
        if getattr(args, req) is None:
            ap.error("missing --%s" % req.replace("_", "-"))
    try:
        result = check(args.carve0_callgrind, args.cond_callgrind,
                       args.carve0_record, args.cond_record)
    except Fail as exc:
        print("p622 ir check Fail: %s" % exc, file=sys.stderr)
        return 1
    if args.synthetic:
        result["synthetic"] = True
    text = json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print("p622 ir check (descriptive, not the stop-rule ratio): "
          "predictor self Ir per eligible miss carve0 %.6f cond %.6f"
          % (result["predictor_self_ir_per_eligible_miss_carve0"],
             result["predictor_self_ir_per_eligible_miss_cond"]))
    print("p622 ir check: scenario %s ratio %s = %.6f threshold %.2f -> %s"
          % (result["scenario"], result["ratio_exact"], result["ratio"],
             THRESHOLD_FLOAT,
             "PASS" if result["pass"] else "FAIL (valid measurement)"))
    return 0


# --------------------------------------------------------------- selftest
def _cg(events: str, blocks: list) -> str:
    """Build a raw callgrind text.

    `blocks` entries: (fn_def, [(cfn_or_None, cost_line), ...]) where a
    cost line following a cfn entry is emitted as `cfn=...` + `calls=N` +
    cost (a call record); a cost line with cfn None is plain self cost.
    """
    lines = ["events: %s" % events, "creator: selftest", "version: 1"]
    for fn_def, costs in blocks:
        lines.append("fn=%s" % fn_def)
        for cfn, cost in costs:
            if cfn is not None:
                lines.append("cfn=%s" % cfn)
                lines.append("calls=1 409000")
            lines.append(cost)
    return "\n".join(lines) + "\n"


def _record(scenario, arm, eligible_phases, absolute, baseline) -> str:
    phases = [{"label": "mixed_ops_%d_%d" % (i * 100000, (i + 1) * 100000),
               "carve_cond": {"eligible_misses": e}} for i, e in
              enumerate(eligible_phases)]
    rec = {"scenario": scenario, "arm": arm, "binary_mode": "feature_on",
           "seed": 42, "scale": 1, "ops": 1000000, "checksum": 12345,
           "p622_d0": {"phases": phases}}
    if absolute is not None:
        cc = {"carve_cond_eligible_misses": absolute}
        if baseline is not None:
            rec["p622_d0"]["baseline"] = {
                "carve_cond": {"eligible_misses": baseline}}
        rec["carve_cond_counters"] = cc
    return json.dumps(rec) + "\n"


def _pass_profiles() -> tuple:
    """Case (a): whole path +1.9% (ratio 1.02) while the predictor-only
    ratio would be ~900x - proves the scope is the whole path."""
    carve0 = _cg("Ir", [
        ("sefer::heap::HeapCore::refill_magazine_miss", [
            ("sefer::heap::depot::reload", "409000 90000"),
            (None, "409000 10000"),
        ]),
        ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
        ("sefer::heap::depot::reload", [(None, "409000 90000")]),
    ])
    cond = _cg("Ir", [
        ("sefer::heap::HeapCore::refill_magazine_miss", [
            ("sefer::heap::HeapCore::"
             "refill_magazine_slow_conditional_observe", "409000 12000"),
            ("sefer::heap::depot::reload", "409000 80000"),
            (None, "409000 10000"),
        ]),
        ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
        ("sefer::heap::HeapCore::refill_magazine_slow_conditional_observe", [
            ("sefer_registry::registry::carve_cond_predictor::"
             "note_would_verdict", "409000 9000"),
            (None, "409000 3000"),
        ]),
        ("sefer_registry::registry::carve_cond_predictor::note_would_verdict", [(None, "409000 9000")]),
        ("sefer::heap::depot::reload", [(None, "409000 80000")]),
    ])
    return carve0, cond


def selftest() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # ---- parser: compressed fn ids, cfn/calls call records
        prof = parse_callgrind(_cg("Ir CacheMisses", [
            ("(0) a::b::my_entry", [
                ("(1) a::b::my_callee", "409000 500 7"),
                (None, "409000 100 3"),
            ]),
            ("(1)", [(None, "409000 250 1")]),
        ]))
        assert prof["self"]["a::b::my_entry"] == 100, prof
        assert prof["call"]["a::b::my_entry"] == 500, prof
        assert prof["inclusive"]["a::b::my_entry"] == 600, prof
        assert prof["self"]["a::b::my_callee"] == 250, prof
        # bare cfn= without a following cost line contributes nothing; a
        # cost line after a cfn= IS a call record (callee-inclusive)
        prof = parse_callgrind("\n".join([
            "events: Ir", "fn=x::f", "cfn=y::only_flagged",
            "fn=y::h", "409000 3", "fn=x::f", "409000 7",
        ]) + "\n")
        assert prof["self"]["x::f"] == 7, prof
        assert prof["self"]["y::h"] == 3 and prof["call"].get("y::h", 0) == 0, prof
        # Ir column not first; truncated cost lines
        prof = parse_callgrind(_cg("CacheMisses Ir", [
            ("(0) z::k", [(None, "409000 9 77"), (None, "409000 4")]),
        ]))
        assert prof["self"]["z::k"] == 77 + 0, prof
        # position token variants and known directives are accepted
        prof = parse_callgrind("\n".join([
            "events: Ir", "positions: line col", "ob=(0) 1", "cob=(1) 1",
            "fl=(2) a.rs", "fi=a.rs", "fe=b.rs", "jcnd=1 2 3", "jump=1 2 3",
            "creator: t", "version: 1", "cmd: t", "pid: 1", "part: 1",
            "desc: x", "summary: 31", "totals: 31", "cfi=(3) c.rs", "cfl=d.rs",
            "fn=(0) a::entry",
            "0X10 409000 1", "* 409000 2", "+3 409000 4", "-2 409000 8",
            "0x10 409000 16",
        ]) + "\n")
        assert prof["self"]["a::entry"] == 1 + 2 + 4 + 8 + 16, prof
        # a cost line without costs is zero, never its line number
        prof = parse_callgrind("positions: line\nevents: Ir\nfn=a\n59\n60 5\n")
        assert prof["self"]["a"] == 5, prof
        # a total that disagrees with the profile's own summary fails
        try:
            parse_callgrind("events: Ir\nsummary: 6\nfn=a\n60 5\n")
            raise AssertionError("summary mismatch must fail")
        except Fail as e:
            assert "summary" in str(e), e
        # committed real profiles of earlier slots (valgrind on ubuntu)
        real = sorted((Path(__file__).resolve().parents[1]).glob(
            "p4[24]8/results/*/callgrind_*.out"))
        assert real, "no committed real callgrind profile found"
        for f in real:
            text = f.read_text(encoding="utf-8")
            assert "cfi=" in text and "\nsummary:" in text, f
            assert sum(parse_callgrind(text)["self"].values()) > 0, f
        # cost line before events: fails
        try:
            parse_callgrind("fn=a\n409000 1\n")
            raise AssertionError("cost before events must fail")
        except Fail:
            pass
        # unknown garbage line fails
        try:
            parse_callgrind("events: Ir\nwhat is this\n")
            raise AssertionError("garbage line must fail")
        except Fail:
            pass
        # CR byte fails
        try:
            parse_callgrind("events: Ir\r\nfn=a\n409000 1\r\n")
            raise AssertionError("CR must fail")
        except Fail:
            pass
        # malformed calls= fails
        try:
            parse_callgrind("events: Ir\nfn=a\ncalls=abc\n409000 1\n")
            raise AssertionError("malformed calls= must fail")
        except Fail:
            pass
        # unknown compressed id reuse fails
        try:
            parse_callgrind("events: Ir\nfn=(9)\n409000 1\n")
            raise AssertionError("unknown fn id must fail")
        except Fail:
            pass
        # ambiguous duplicate short names fail
        prof = parse_callgrind(_cg("Ir", [
            ("mod_a::cond_miss_begin", [(None, "409000 5")]),
            ("mod_b::cond_miss_begin", [(None, "409000 6")]),
        ]))
        try:
            cold_path_ir(prof["inclusive"], ("cond_miss_begin",))
            raise AssertionError("ambiguous symbol must fail")
        except Fail:
            pass

        # ---- end-to-end cases
        r0 = td / "c0.rec"
        rc = td / "cc.rec"
        r0.write_text(_record("wild", "sefer_carve0", [600], None, None),
                      encoding="utf-8")
        rc.write_text(_record("wild", "sefer_carve_cond", [600], None, None),
                      encoding="utf-8")
        carve0_cg, cond_cg = _pass_profiles()
        f0 = td / "c0.cg"
        fc = td / "cc.cg"
        f0.write_text(carve0_cg, encoding="utf-8")
        fc.write_text(cond_cg, encoding="utf-8")
        # (a) PASS: whole path 100000 -> 102000, equal eligible -> 1.02;
        #     predictor-only ratio would be 9000/10 = 900 >> 1.05
        res = check(f0, fc, r0, rc)
        assert res["pass"] is True and res["ratio_exact"] == "51/50", res
        assert res["carve0_cold_ir"] == 100000, res
        assert res["cond_cold_ir"] == 102000, res
        assert res["predictor_self_ir_carve0"] == 10, res
        assert res["predictor_self_ir_cond"] == 9010, res
        assert (res["predictor_self_ir_cond"]
                / res["predictor_self_ir_carve0"]) > 100, res
        # (b) FAIL but valid: cond inclusive 106000 -> ratio 1.06
        cond_fail = _cg("Ir", [
            ("sefer::heap::HeapCore::refill_magazine_miss", [
                ("sefer::heap::HeapCore::"
                 "refill_magazine_slow_conditional_observe", "409000 16000"),
                ("sefer::heap::depot::reload", "409000 80000"),
                (None, "409000 10000"),
            ]),
            ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
            ("sefer::heap::HeapCore::refill_magazine_slow_conditional_observe", [
                ("sefer_registry::registry::carve_cond_predictor::"
                 "note_would_verdict", "409000 9000"),
                (None, "409000 7000"),
            ]),
            ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
             [(None, "409000 9000")]),
            ("sefer::heap::depot::reload", [(None, "409000 80000")]),
        ])
        fc.write_text(cond_fail, encoding="utf-8")
        res = check(f0, fc, r0, rc)
        assert res["pass"] is False and abs(res["ratio"] - 1.06) < 1e-9, res
        # (c) exact 1.05 boundary passes ("21/20"), just above fails:
        # carve0 entry inclusive = 89990+10010 = 100000; cond entry inclusive
        # = 5000+10000+85000+5000 = 105000 -> exactly 21/20.
        f0.write_text(_cg("Ir", [
            ("ent::refill_magazine_miss", [
                ("cal::reload", "409000 89990"), (None, "409000 10010"),
            ]),
            ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
            ("cal::reload", [(None, "409000 89990")]),
        ]), encoding="utf-8")
        fc.write_text(_cg("Ir", [
            ("ent::refill_magazine_miss", [
                ("sefer_registry::registry::carve_cond_predictor::note_would_verdict", "409000 5000"),
                ("ent::refill_magazine_slow_conditional_observe",
                 "409000 10000"),
                ("cal::reload", "409000 85000"), (None, "409000 5000"),
            ]),
            ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
            ("ent::refill_magazine_slow_conditional_observe",
             [(None, "409000 10000")]),
            ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
             [(None, "409000 5000")]),
            ("cal::reload", [(None, "409000 85000")]),
        ]), encoding="utf-8")
        # carve0 path = 89990+10010+10 = 100010
        # cond path   = 85000+5000+10000+5000+10 = 105010 -> exact 21/20
        res = check(f0, fc, r0, rc)
        assert res["pass"] is True and res["ratio_exact"] == "21/20", res
        # just above: cond entry inclusive 105020 -> ratio > 1.05
        fc.write_text(_cg("Ir", [
            ("ent::refill_magazine_miss", [
                ("sefer_registry::registry::carve_cond_predictor::note_would_verdict", "409000 5010"),
                ("ent::refill_magazine_slow_conditional_observe",
                 "409000 10010"),
                ("cal::reload", "409000 85000"), (None, "409000 5000"),
            ]),
            ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
            ("ent::refill_magazine_slow_conditional_observe",
             [(None, "409000 10010")]),
            ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
             [(None, "409000 5010")]),
            ("cal::reload", [(None, "409000 85000")]),
        ]), encoding="utf-8")
        # cond path = 85000+5000+10010+5010+10 = 105030 -> ratio 105030/100010
        res = check(f0, fc, r0, rc)
        assert res["pass"] is False and res["ratio"] > THRESHOLD_FLOAT, res

        # (d) missing required symbols fail closed (not zero)
        f0.write_text(carve0_cg, encoding="utf-8")
        fc.write_text(cond_cg, encoding="utf-8")
        missing_entry = _cg("Ir", [
            ("sefer_registry::registry::carve_cond_predictor::cond_miss_begin", [(None, "409000 10")]),
            ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
             [(None, "409000 9000")]),
            ("ent::refill_magazine_slow_conditional_observe",
             [(None, "409000 12000")]),
            ("cal::reload", [(None, "409000 80000")]),
        ])
        fc.write_text(missing_entry, encoding="utf-8")
        try:
            check(f0, fc, r0, rc)
            raise AssertionError("missing entry must fail")
        except Fail:
            pass
        for drop in ("refill_magazine_slow_conditional_observe",
                     "note_would_verdict", "cond_miss_begin"):
            if drop == "cond_miss_begin":
                fc.write_text(_cg("Ir", [
                    ("sefer::heap::HeapCore::refill_magazine_miss", [
                        ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
                         "409000 9000"),
                        ("sefer::heap::HeapCore::"
                         "refill_magazine_slow_conditional_observe",
                         "409000 12000"),
                        ("sefer::heap::depot::reload", "409000 80000"),
                        (None, "409000 10000"),
                    ]),
                    ("sefer_registry::registry::carve_cond_predictor::note_would_verdict",
                     [(None, "409000 9000")]),
                    ("sefer::heap::HeapCore::"
                     "refill_magazine_slow_conditional_observe",
                     [(None, "409000 12000")]),
                    ("sefer::heap::depot::reload", [(None, "409000 80000")]),
                ]), encoding="utf-8")
            else:
                if drop == "note_would_verdict":
                    prefix = "sefer_registry::registry::carve_cond_predictor::"
                else:
                    prefix = "sefer::heap::HeapCore::"
                src = cond_cg.replace(prefix + drop, "other::renamed_fn")
                fc.write_text(src, encoding="utf-8")
            try:
                check(f0, fc, r0, rc)
                raise AssertionError("missing %s must fail" % drop)
            except Fail:
                pass

        # (f) eligible cross-check against absolute counters minus baseline
        f0.write_text(carve0_cg, encoding="utf-8")
        fc.write_text(cond_cg, encoding="utf-8")
        rc.write_text(_record("wild", "sefer_carve_cond", [600], 610, 10),
                      encoding="utf-8")
        res = check(f0, fc, r0, rc)
        assert res["cond_eligible_misses"] == 600, res
        rc.write_text(_record("wild", "sefer_carve_cond", [600], 610, 20),
                      encoding="utf-8")
        try:
            check(f0, fc, r0, rc)
            raise AssertionError("eligible cross-check must fail")
        except Fail:
            pass
        # scenario mismatch fails
        r0b = td / "c0b.rec"
        r0b.write_text(_record("grow64", "sefer_carve0", [600], None, None),
                       encoding="utf-8")
        try:
            check(f0, fc, r0b, rc)
            raise AssertionError("scenario mismatch must fail")
        except Fail:
            pass
        # zero eligible fails
        rc.write_text(_record("wild", "sefer_carve_cond", [0], None, None),
                      encoding="utf-8")
        try:
            check(f0, fc, r0, rc)
            raise AssertionError("zero eligible must fail")
        except Fail:
            pass
    print("p622 ir check selftest OK: callgrind parsing (compressed fn ids,")
    print("cfn=/calls= call records as callee-inclusive Ir, non-zero Ir")
    print("column, truncated cost lines, position token variants, garbage /")
    print("CR / malformed-input fail-closed), inclusive cold-refill-path")
    print("scope (whole refill_magazine_miss path, predictor-only ratio")
    print("proved >> the whole-path ratio), exact 1.05 boundary, required-")
    print("symbol fail-closed negatives, eligible cross-check, mismatch /")
    print("zero-eligible negatives all behave as frozen.")


if __name__ == "__main__":
    sys.exit(main())
