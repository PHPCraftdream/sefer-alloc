#!/usr/bin/env python3
"""P597 Stage-0 slot helpers.

Subcommands used by the workflow shell blocks (no inline Python in YAML):
  sample      normalize one fake/real judge sample into a strict raw.jsonl record
  oracle      validate one activation-oracle record into oracle.jsonl
  callgrind   parse one RAW Callgrind .out (before gzip) into curated per-symbol Ir rows
  provenance  assemble provenance.json from captured commit/tree files
  --selftest  run the digest selftest AND the offline shell emulation
"""
import argparse
import contextlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENARIOS = ("grow64", "grow1k", "growmix", "regrow", "large", "wild", "phase")
COMPARATORS = ("x", "xa", "b2", "mi")
ARMS = ("b", "x", "xa", "b2", "mi")
# Curated Callgrind profile inventory (A2), built ONLY from symbols verified in
# real raw Callgrind profiles: docs/perf/j7/raw/grow64.sefer.lines.out.gz and
# docs/perf/j7/raw/ir.grow64.sefer.txt / ir.grow64.mi.txt (plus the archived
# P590 profiles for cross-reference). Each entry is (label, exact emitted
# symbol or None, mandatory_anchor). Labels whose exact symbol is None are the
# logical source-level names: they are recorded as "absent from profile" with a
# reason and null costs when the profile carries no matching fn=/cfn= (never
# zero, never an enclosing total, never a proxy row). The observed
# compiler-emitted functions flush_class_internal / try_carve_batch are listed
# as their OWN rows (actual emitted functions, NOT replacements/proxies for the
# source labels). alloc_small/pop_free have no fn=/cfn= in ANY real profile
# (inlined/not emitted) and are explicitly absent.
HC = '<sefer_alloc::registry::heap_core::core::HeapCore>::'
HC_OLD = '<sefer_registry::registry::heap_core::core::HeapCore>::'
AC = '<sefer_alloc::alloc_core::alloc_core::alloc_core_impl::AllocCore>::'
AC_OLD = '<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::'
# Each entry is (label, accepted exact-symbol spellings, mandatory_anchor). The
# spellings are the EXACT full-symbol suffixes verified in the real raw
# profiles: the current j7 profiles (grow64.sefer.lines.out.gz,
# ir.grow64.sefer.txt / ir.grow64.mi.txt) and the P609 profile
# (cg-grow64-sefer-s0.125-cacheno.out) use different module paths for the same
# functions, so both verified spellings are accepted; the match must be unique
# and the row records the ACTUAL full emitted symbol. Logical source labels
# have no emitted symbol (None): they are recorded as "absent from profile"
# with a reason and null costs when no fn=/cfn= carries the name (never zero,
# never an enclosing total, never a proxy row). The observed compiler-emitted
# functions flush_class_internal / try_carve_batch are their OWN rows (actual
# emitted functions, NOT replacements/proxies). alloc_small/pop_free have no
# fn=/cfn= in ANY real profile (inlined/not emitted) and are explicitly absent.
SEFER_ROWS = (
    ("run_alloc", ('<g1_wild_judge::Run>::alloc', '<g1_wild_judge::enabled::run::Run>::alloc'), True),
    ("run_free", ('<g1_wild_judge::Run>::free', '<g1_wild_judge::enabled::run::Run>::free'), True),
    ("a_alloc", ('g1_wild_judge::a_alloc', 'g1_wild_judge::enabled::dispatch::a_alloc'), True),
    ("a_dealloc", ('g1_wild_judge::a_dealloc', 'g1_wild_judge::enabled::dispatch::a_dealloc'), True),
    ("flush_class_internal", (AC + 'flush_class_internal', AC_OLD + 'flush_class_internal'), True),
    ("try_carve_batch", (AC + 'try_carve_batch', AC_OLD + 'try_carve_batch'), True),
    ("refill_magazine_miss", (HC + 'refill_magazine_miss', HC_OLD + 'refill_magazine_miss'), True),
    ("flush_run", None, False),
    ("carve_block_with_refill", None, False),
    ("alloc_small", None, False),
    ("pop_free", None, False),
)
MI_ROWS = (
    ("run_alloc", ('<g1_wild_judge::Run>::alloc', '<g1_wild_judge::enabled::run::Run>::alloc'), True),
    ("run_free", ('<g1_wild_judge::Run>::free', '<g1_wild_judge::enabled::run::Run>::free'), True),
    ("a_alloc", ('g1_wild_judge::a_alloc', 'g1_wild_judge::enabled::dispatch::a_alloc'), True),
    ("a_dealloc", ('g1_wild_judge::a_dealloc', 'g1_wild_judge::enabled::dispatch::a_dealloc'), True),
    ("mi_free", ('mi_free',), True),
    ("mi_malloc_aligned", ('mi_malloc_aligned',), True),
)
# FD-B (arm sefer-fd, cfg p597_fd) has NO magazine: the free-direct own-free
# path removes the magazine store entirely, so the real FD-B raw Callgrind
# profile (.rush/p625data/cg-grow64-sefer-fd-s0.125-cacheno.out, verified) does
# NOT contain flush_class_internal / try_carve_batch / refill_magazine_miss
# (it DOES contain run_alloc / run_free / a_alloc / a_dealloc with the exact
# enabled::run / enabled::dispatch spellings above and
# AllocCore::alloc_small_via_discovery, which the alloc_small label matches by
# its substring rule). FD_ROWS therefore keeps the three magazine anchors with
# the same spellings but OPTIONAL-for-FD: when absent they are emitted as
# "absent from profile" rows with the dedicated FD_ABSENT_REASONS reason
# (absence is NOT a failure for sefer-fd); if present they are recorded exact
# as usual. For arm "sefer" and "mi" nothing changes: a missing mandatory
# anchor there still hard-fails (SEFER_ROWS / MI_ROWS unchanged).
FD_ROWS = (
    ("run_alloc", ('<g1_wild_judge::Run>::alloc', '<g1_wild_judge::enabled::run::Run>::alloc'), True),
    ("run_free", ('<g1_wild_judge::Run>::free', '<g1_wild_judge::enabled::run::Run>::free'), True),
    ("a_alloc", ('g1_wild_judge::a_alloc', 'g1_wild_judge::enabled::dispatch::a_alloc'), True),
    ("a_dealloc", ('g1_wild_judge::a_dealloc', 'g1_wild_judge::enabled::dispatch::a_dealloc'), True),
    ("flush_class_internal", (AC + 'flush_class_internal', AC_OLD + 'flush_class_internal'), False),
    ("try_carve_batch", (AC + 'try_carve_batch', AC_OLD + 'try_carve_batch'), False),
    ("refill_magazine_miss", (HC + 'refill_magazine_miss', HC_OLD + 'refill_magazine_miss'), False),
    ("flush_run", None, False),
    ("carve_block_with_refill", None, False),
    ("alloc_small", None, False),
    ("pop_free", None, False),
)
PROFILE_ROWS = {"sefer": SEFER_ROWS, "sefer-fd": FD_ROWS, "mi": MI_ROWS}
ABSENT_REASONS = {
    "flush_run": "source-level flush_run is not emitted: LLVM inlined/renamed it into the observed AllocCore::flush_class_internal; no fn=/cfn= named flush_run exists in the real Callgrind profile",
    "carve_block_with_refill": "source-level carve_block_with_refill is not emitted: LLVM inlined/renamed it into the observed AllocCore::try_carve_batch; no fn=/cfn= named carve_block_with_refill exists in the real Callgrind profile",
    "alloc_small": "no fn=/cfn= containing alloc_small exists in the real Callgrind profile (inlined / not emitted); never mapped to enclosing totals, proxies, or zero",
    "pop_free": "no fn=/cfn= containing pop_free exists in the real Callgrind profile (inlined / not emitted); never mapped to enclosing totals, proxies, or zero",
}
# Dedicated absent-from-profile reason for the three magazine anchors on the
# sefer-fd (FD-B) arm, where absence is the VERIFIED real-profile state (FD-B
# has no magazine store, so no fn=/cfn= for these symbols can exist). All other
# FD-B absent rows keep the shared ABSENT_REASONS text.
_FD_MAGAZINE_REASON = ("FD-B has no magazine: the free-direct own-free path removes the magazine store, "
                       "so no fn=/cfn= for this magazine symbol exists in the real FD-B raw Callgrind "
                       "profile (.rush/p625data/cg-grow64-sefer-fd-s0.125-cacheno.out)")
FD_ABSENT_REASONS = dict(ABSENT_REASONS,
    flush_class_internal=_FD_MAGAZINE_REASON,
    try_carve_batch=_FD_MAGAZINE_REASON,
    refill_magazine_miss=_FD_MAGAZINE_REASON)
ACTIVATION = ("fd_frees", "own_small_frees", "registry_magazine_pushes", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears", "own_small_free_share", "cfg_active", "compiled_marker")
# NEW P597 activation-oracle JSON schema emitted by examples/g1_wild_judge/p597_diag.rs.
ORACLE_KEYS = ("cfg_active", "compiled_marker", "arm_identity", "scenario", "own_small_frees", "fd_frees", "own_small_free_share", "registry_magazine_pushes", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears", "slow_find_segment_calls", "magazine_cursor_events", "oracle_contract", "oracle_pass")
ORACLE_ARM_IDENTITY = {"x": "fd-b", "xa": "fd-a"}
# P371 slow-path guard (examples/g1_wild_judge/slow_path_diag.rs line 131:
# matches!(scenario, "grow64" | "growmix" | "regrow")) — grow1k is NOT subject
# to the old nonzero slow_find condition.
GROWTH_SCENARIOS = ("grow64", "growmix", "regrow")
FD_COUNTERS = ("fd_frees", "fd_links", "fd_pending_hits", "fd_scalar_allocs", "directory_sets", "directory_clears")


class Invalid(ValueError):
    pass


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise Invalid("duplicate JSON key: " + k)
        d[k] = v
    return d


def load(s):
    try:
        return json.loads(s, object_pairs_hook=unique, parse_constant=lambda x: (_ for _ in ()).throw(Invalid("non-finite JSON: " + x)))
    except (json.JSONDecodeError, UnicodeError) as e:
        raise Invalid("invalid JSON: " + str(e))


def fail(msg):
    print("P597 slot tools: " + msg, file=sys.stderr)
    raise SystemExit(2)


def _parse_record_text(text):
    """Shared JSON-record parse/validate path for both readers below."""
    r = load(text)
    if type(r) is not dict:
        fail("record is not a JSON object")
    return r


def read_single_record(path):
    """STRICT production reader: the file must be EXACTLY one JSON line.

    Used by cmd_sample (and the callgrind --raw record): production timed
    builds print pure JSON with a single trailing newline.
    """
    text = Path(path).read_text(encoding="utf-8")
    if not text.endswith("\n") or text.count("\n") != 1:
        fail("expected exactly one JSON record ending in a single newline: " + str(path))
    return _parse_record_text(text)


_RESULT_LINE = re.compile(r"^RESULT [A-Za-z_][A-Za-z0-9_]*=\S+$")


def read_diagnostic_record(path):
    """Reader for the REAL bench-internals diagnostic output (used by cmd_oracle).

    The real diagnostic judge prints 23 `RESULT <ident>=<value>` lines and then
    ONE JSON record as the last line (verified against the captured
    .rush/p624data/oracle-sample.json; checked-in fixture
    p597_oracle_fixture.json). Contract: the text ends with exactly one
    trailing newline; the JSON record is the LAST NONEMPTY line; every other
    NONEMPTY line must match ^RESULT [A-Za-z_][A-Za-z0-9_]*=\\S+$; empty or
    whitespace-only lines before the record are tolerated; ANY other line
    content fails with a message naming the offending line.
    """
    text = Path(path).read_text(encoding="utf-8")
    if not text.endswith("\n") or text.endswith("\n\n"):
        fail("expected diagnostic output ending in exactly one trailing newline: " + str(path))
    lines = text.split("\n")[:-1]
    nonempty = [(i, line) for i, line in enumerate(lines, 1) if line.strip()]
    if not nonempty:
        fail("no JSON record found in diagnostic output: " + str(path))
    for i, line in nonempty[:-1]:
        if not _RESULT_LINE.match(line):
            fail("expected a 'RESULT ident=value' line before the JSON record, offending line %d: %r (%s)" % (i, line, path))
    return _parse_record_text(nonempty[-1][1] + "\n")


def require_number(r, key):
    x = r.get(key)
    if type(x) not in (int, float) or not math.isfinite(x) or x <= 0:
        fail("invalid or missing judge field: " + key)
    return float(x)


def cmd_sample(a):
    if a.round not in range(7): fail("round must be 0..6")
    if a.comparator not in COMPARATORS: fail("invalid comparator")
    if a.arm not in ARMS: fail("invalid arm")
    if a.position not in range(1, 5): fail("block position must be 1..4")
    expected = "b" if a.position in (1, 4) else a.comparator
    if a.arm != expected:
        fail(f"ABBA identity violated: position {a.position} requires arm {expected}, got {a.arm}")
    r = read_single_record(a.raw)
    if type(r["checksum"]) is not int: fail("checksum is not integer")
    require_number(r, "ns_per_op")
    require_number(r, "peak_rss")
    r.update(scenario=a.scenario, round=a.round, comparator=a.comparator, block_position=a.position, arm=a.arm, seed=1, scale=1)
    print(json.dumps(r, separators=(",", ":"), allow_nan=False))


def validate_oracle(o, arm, scenario, raise_):
    """Validate the NEW p597_diag.rs oracle object; return it on success.

    raise_ is `fail` in the helper (SystemExit) and an Invalid-raiser in the
    digest, so both enforce the exact same contract.
    """
    if any(k not in o for k in ORACLE_KEYS): raise_("incomplete oracle keys")
    if o["cfg_active"] is not True or o["compiled_marker"] is not True or o["oracle_pass"] is not True:
        raise_("oracle cfg/compiled/oracle_pass marker absent")
    if o["arm_identity"] != ORACLE_ARM_IDENTITY[arm]:
        raise_(f"arm_identity {o['arm_identity']!r} does not match arm {arm} (expected {ORACLE_ARM_IDENTITY[arm]})")
    if o["scenario"] != scenario: raise_("oracle scenario mismatch")
    own = o["own_small_frees"]
    if type(own) is not int or own <= 0: raise_("invalid own_small_frees denominator")
    for k in FD_COUNTERS:
        if type(o[k]) is not int or o[k] < 0: raise_("invalid oracle diagnostic counter: " + k)
    if o["registry_magazine_pushes"] != 0: raise_("unexpected registry magazine pushes")
    if o["fd_frees"] > own: raise_("fd_frees exceeds own_small_frees denominator")
    share = o["own_small_free_share"]
    if type(share) not in (int, float) or not math.isfinite(share) or share < 0:
        raise_("invalid own_small_free_share")
    if abs(share - o["fd_frees"] / own) > 1e-9: raise_("own_small_free_share inconsistent with fd_frees/own_small_frees")
    if o["fd_frees"] / own < .99 or share < .99: raise_("FD activation below .99")
    slow = o["slow_find_segment_calls"]
    if slow is not None and (type(slow) is not int or slow < 0): raise_("invalid slow_find_segment_calls")
    if scenario in GROWTH_SCENARIOS and (slow is None or slow <= 0):
        raise_("P371-guarded growth scenario requires slow_find_segment_calls > 0")
    cur = o["magazine_cursor_events"]
    if cur is not None and (type(cur) is not int or cur < 0): raise_("invalid magazine_cursor_events")
    if arm == "x":
        if o["fd_pending_hits"] + o["fd_scalar_allocs"] <= 0:
            raise_("fd-b requires fd_pending_hits + fd_scalar_allocs > 0")
    else:
        if cur is None or cur <= 0:
            raise_("fd-a requires magazine_cursor_events > 0")
    if not isinstance(o["oracle_contract"], str) or not o["oracle_contract"]:
        raise_("oracle_contract text absent")
    return o


def cmd_oracle(a):
    if a.arm not in ORACLE_ARM_IDENTITY: fail("oracle arm must be x or xa")
    # The diagnostic build prints RESULT lines + the JSON record (real shape);
    # only the timed sample path keeps the strict single-line reader.
    r = read_diagnostic_record(a.raw)
    o = r.get("p597_activation_oracle")
    if not isinstance(o, dict): fail("missing P597 activation oracle")
    payload = validate_oracle(o, a.arm, a.scenario, fail)
    if type(r["checksum"]) is not int: fail("checksum is not integer")
    payload.update(scenario=a.scenario, arm=a.arm, checksum=r["checksum"])
    print(json.dumps(payload, separators=(",", ":"), allow_nan=False))


_ANNOTATE_ROW = re.compile(r"^\s*([0-9][0-9,]*)\s+(.+?)\s*$")
_PCT = re.compile(r"[0-9]+(?:\.[0-9]+)?%$")


def annotate_rows(text):
    """Parse callgrind_annotate function rows from text.

    Returns a list of (line_number, Ir, source_function) tuples. Real rows look
    like `  Ir (pct%)  file:function [binary]`: the location token is
    file:function and the `[binary]` token (e.g.
    `[<scratch>/ab/tgt-j6/release/examples/g1_wild_judge]`) is a separate final
    token and is stripped. Percent columns are dropped; the final non-bracket
    token must contain the ':' of a file:function location, so totals/headers
    are skipped.
    Re-exported so tests can parse genuine annotate output directly.
    """
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        m = _ANNOTATE_ROW.match(line)
        if not m:
            continue
        toks = [t for t in m.group(2).split() if not _PCT.match(t)]
        if toks and toks[-1].startswith("[") and toks[-1].endswith("]"):
            toks = toks[:-1]  # separate final [binary] token
        if not toks or ":" not in toks[-1]:
            continue  # totals/headers carry no file:function location
        rows.append((n, int(m.group(1).replace(",", "")), toks[-1].split(":", 1)[1]))
    return rows


NAME_SPACE = {'fn': 'fn', 'cfn': 'fn', 'ob': 'ob', 'cob': 'ob',
              'fl': 'fl', 'fi': 'fl', 'fe': 'fl', 'cfl': 'fl', 'cfi': 'fl', 'cfe': 'fl'}
_COMPRESSED = re.compile(r"^\((\d+)\)(?: (.*))?$")


def parse_callgrind(text, check_summary=True):
    """Parse a RAW Callgrind `.out` (positions: line) with an Ir event column.

    Accepts single-event Ir profiles and multi-event (e.g. --cache-sim=yes)
    profiles: the `events:` header is read, the exact Ir column index is used
    for all self/call/summary costs, and the summary line must carry exactly
    one value per declared event. Cost lines (self and call costs) with
    omitted TRAILING zero event columns are accepted and zero-padded to the
    declared width (real --cache-sim=yes profiles truncate trailing zeros;
    per the P592 reference parser p592_callgrind/p592_results_digest.py); a
    line with MORE columns than declared events is still rejected. Returns (summary, self_ir, call_ir,
    calls_in) keyed by full demangled function name, per the P590 reference
    semantics (p590_callgrind/p590_results_digest.py): inclusive Ir of a
    function = its self Ir + the inclusive Ir of calls it makes (i.e. call
    costs attributed away from the caller), excluding direct self-recursion;
    calls_in counts incoming calls. Profiles without an Ir column are
    rejected; all records stay Ir-only. check_summary=False skips the final
    body-vs-summary comparison (for HEAD-fragment fixtures whose body is a
    strict subset of the whole-run costs); the production CLI path always
    uses the default True.
    """
    names = {}
    self_ir, call_ir, calls_in = {}, {}, {}
    summary = None
    events = None
    ir_idx = None
    fn = cfn = None
    pending = None
    for raw in text.splitlines():
        line = raw.strip()
        if pending is not None:
            parts = line.split()
            if len(parts) > 1 + len(events):
                raise Invalid("bad call cost line: " + raw)
            parts += ["0"] * (1 + len(events) - len(parts))
            target, count = pending
            calls_in[target] = calls_in.get(target, 0) + count
            if target != fn:
                call_ir[fn] = call_ir.get(fn, 0) + int(parts[1 + ir_idx])
            pending = None
            continue
        if not line or line.startswith('#'):
            continue
        key, sep, val = line.partition('=')
        if sep and key in NAME_SPACE:
            space = NAME_SPACE[key]
            m = _COMPRESSED.match(val)
            if m:
                if m.group(2) is not None:
                    names[(space, m.group(1))] = m.group(2)
                val = names[(space, m.group(1))]
            if key == 'fn':
                fn = val
            elif key == 'cfn':
                cfn = val
            continue
        if sep and key == 'calls':
            if cfn is None or fn is None:
                raise Invalid("calls= outside a function")
            pending = (cfn, int(val.split()[0]))
            continue
        if sep and key in ('jump', 'jcnd'):
            raise Invalid("jump collection is not supported")
        if line.startswith('events:'):
            events = line.split(':', 1)[1].split()
            if 'Ir' not in events:
                raise Invalid("profile has no Ir event column: %r" % (events,))
            ir_idx = events.index('Ir')
            continue
        if line.startswith('summary:'):
            parts = line.split(':', 1)[1].split()
            if events is None or len(parts) != len(events):
                raise Invalid("summary column count does not match events: " + raw)
            summary = int(parts[ir_idx])
            continue
        if line[0].isdigit() or line[0] in '+-*':
            parts = line.split()
            if len(parts) > 1 + len(events):
                raise Invalid("cost line column count does not match events: " + raw)
            if fn is None:
                raise Invalid("cost line outside a function")
            parts += ["0"] * (1 + len(events) - len(parts))
            self_ir[fn] = self_ir.get(fn, 0) + int(parts[1 + ir_idx])
    if events is None:
        raise Invalid("profile has no events header")
    # P592-reference reconciliation (p592_callgrind/p592_results_digest.py
    # checks body <= total, never strict equality): real profiles may under-run
    # their own summary. Observed evidence, run 49925549959 cache-sim profile
    # (.rush/p628data/cg-wild-sefer-s0.125-cacheyes.out): summary Ir 35158590
    # vs body/totals: 35158588 (Delta=2, ~5.7e-8 of total; only the Ir column
    # diverges). Body ABOVE summary stays invalid; summary must never exceed
    # body by more than 1e-6 relative.
    body = sum(self_ir.values())
    if check_summary and (summary is None or body > summary or summary - body > 1e-6 * summary):
        raise Invalid("self costs do not add up to the summary")
    return summary, self_ir, call_ir, calls_in


def profile_rows(text, arm):
    """Curated inventory rows for one raw profile text.

    Returns (summary, rows) where each row is a dict with label, symbol
    (exact emitted name or None), presence ('exact' / 'absent from profile'),
    self_ir, inclusive_ir, calls and reason. Absent rows carry null costs —
    never zero. Mandatory anchors missing from the profile raise Invalid.
    """
    summary, self_ir, call_ir, calls_in = parse_callgrind(text)
    names = set(self_ir) | set(call_ir)
    # sefer-fd (FD-B) absent rows use the dedicated magazine reasons; sefer/mi
    # keep the shared ones.
    reasons = FD_ABSENT_REASONS if arm == "sefer-fd" else ABSENT_REASONS
    rows = []
    missing = []
    ambiguous = []
    for label, spellings, anchor in PROFILE_ROWS[arm]:
        if spellings is None:
            hits = [n for n in names if label in n]
            if hits:
                if len(hits) > 1:
                    ambiguous.append((label, hits))
                    continue
                sym = hits[0]
            else:
                rows.append({"label": label, "symbol": None,
                             "presence": "absent from profile",
                             "self_ir": None, "inclusive_ir": None, "calls": None,
                             "reason": reasons[label]})
                continue
        else:
            hits = [n for n in names if any(n.endswith(s) for s in spellings)]
            if len(hits) > 1:
                ambiguous.append((label, hits))
                continue
            sym = hits[0] if hits else None
        if sym is not None and (sym in self_ir or sym in call_ir):
            rows.append({"label": label, "symbol": sym, "presence": "exact",
                         "self_ir": self_ir.get(sym, 0),
                         "inclusive_ir": self_ir.get(sym, 0) + call_ir.get(sym, 0),
                         "calls": calls_in.get(sym, 0), "reason": None})
        elif anchor:
            missing.append((label, spellings))
        else:
            rows.append({"label": label, "symbol": None,
                         "presence": "absent from profile",
                         "self_ir": None, "inclusive_ir": None, "calls": None,
                         "reason": reasons[label]})
    if missing:
        raise Invalid("mandatory profile anchors absent from raw Callgrind profile: "
                      + "; ".join(f"{l} -> any of {s}" for l, s in missing))
    if ambiguous:
        raise Invalid("ambiguous curated-symbol matches in raw Callgrind profile: "
                      + "; ".join(f"{l} -> {h}" for l, h in ambiguous))
    return summary, rows


def symbol_in_function(func, sym):
    """True when sym appears in func as a whole path segment (a suffix of the
    long Rust path with `:`/`(`/start before it and end/`(`/':' after it), so
    `a_alloc` never matches inside e.g. `xma_alloc`."""
    i = func.rfind(sym)
    while i != -1:
        end = i + len(sym)
        if (i == 0 or func[i - 1] in ":(") and (end == len(func) or func[end] in "(:"):
            return True
        i = func.rfind(sym, 0, i)
    return False


def cmd_callgrind(a):
    if a.arm not in PROFILE_ROWS: fail("invalid callgrind arm")
    if a.cache not in ("yes", "no"): fail("cache must be yes or no")
    r = read_single_record(a.raw)
    if type(r["checksum"]) is not int: fail("raw checksum is not integer")
    if type(r.get("ops")) is not int or r["ops"] <= 0: fail("raw ops invalid or missing")
    text = Path(a.profile).read_text(encoding="utf-8", errors="replace")
    try:
        total, rows = profile_rows(text, a.arm)
    except Invalid as e:
        fail("raw Callgrind profile " + a.profile + ": " + str(e))
    if total <= 0: fail("invalid program total Ir in " + a.profile)
    ir_per_op = total / r["ops"]
    if not math.isfinite(ir_per_op) or ir_per_op <= 0: fail("invalid Ir per op")
    print(json.dumps({"scenario": a.scenario, "arm": a.arm, "scale": float(a.scale),
                      "cache_sim": a.cache == "yes", "checksum": r["checksum"],
                      "total_ir": total, "ops": r["ops"], "ir_per_op": ir_per_op,
                      "rows": rows}, separators=(",", ":"), allow_nan=False))


def cmd_provenance(a):
    d = Path(a.dir)
    commit = (d / "commit.txt").read_text(encoding="utf-8").strip()
    tree = (d / "tree.txt").read_text(encoding="utf-8").strip()
    if not commit or not tree: fail("empty provenance identity")
    (d / "provenance.json").write_text(json.dumps({"clean": True, "commit": commit, "tree": tree}, separators=(",", ":")) + "\n", encoding="utf-8")


def selftest():
    sys.path.insert(0, str(HERE))
    import p597_results_digest as digest
    digest.selftest()

    # A1 regression: annotate_rows on the REAL checked-in callgrind_annotate
    # output (docs/perf/j7/raw/ir.grow64.mi.txt). Its rows carry the optional
    # trailing `[binary]` token. Rows 8 and 14 (plus 11) are exact real evidence.
    mi_txt = (HERE.parent / "j7" / "raw" / "ir.grow64.mi.txt").read_text(encoding="utf-8", errors="replace")
    parsed = {n: (ir, func) for n, ir, func in annotate_rows(mi_txt)}
    assert parsed[8] == (92327981, "mi_free"), parsed.get(8)
    assert parsed[12] == (54525952, "g1_wild_judge::a_alloc"), parsed.get(12)
    assert parsed[14] == (29360128, "mi_malloc_aligned"), parsed.get(14)
    # Totals/header lines are skipped; every parsed function keeps its location.
    assert all("PROGRAM TOTALS" not in f for _, f in parsed.values())
    # Same rows WITHOUT the [binary] suffix parse identically; the suffix is
    # stripped and never leaks into the symbol.
    suffixed = "54,525,952 ( 5.80%)  ???:g1_wild_judge::a_alloc [<scratch>/ab/tgt-j6/release/examples/g1_wild_judge]"
    plain = "54,525,952 ( 5.80%)  ???:g1_wild_judge::a_alloc"
    assert annotate_rows(suffixed + "\n" + plain) == [(1, 54525952, "g1_wild_judge::a_alloc"), (2, 54525952, "g1_wild_judge::a_alloc")]
    assert annotate_rows("940,856,537 (100.0%)  PROGRAM TOTALS\nIr                    file:function\n") == []

    # A2 unit check: parse_callgrind validates the raw profile and rejects a
    # self-cost/summary mismatch, mirroring the P590 reference semantics.
    good = "# callgrind format\nevents: Ir\nsummary: 30\nfn=f\n0 10\ncfn=g\ncalls=2 0\n0 20\nfn=g\n0 20\n"
    summary, self_ir, call_ir, calls_in = parse_callgrind(good)
    assert (summary, self_ir, call_ir, calls_in) == (30, {"f": 10, "g": 20}, {"f": 20}, {"g": 2})
    # A2 multi-event regression (--cache-sim=yes profiles): the Ir column is
    # located via the events header and used for every cost, including when Ir
    # is NOT the first event; extra cache columns never leak into Ir.
    ev = "Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw"
    multi = ("# callgrind format\nevents: " + ev + "\nsummary: 30 1 2 3 4 5 6 7 8\n"
             "fn=f\n0 10 1 1 1 1 1 1 1 1\ncfn=g\ncalls=2 0\n0 20 1 1 1 1 1 1 1 1\n"
             "fn=g\n0 20 1 1 1 1 1 1 1 1\n")
    assert parse_callgrind(multi) == (30, {"f": 10, "g": 20}, {"f": 20}, {"g": 2})
    ir_second = ("# callgrind format\nevents: Dr Ir Dw\nsummary: 5 30 6\n"
                 "fn=f\n0 7 10 1\ncfn=g\ncalls=2 0\n0 8 20 1\n"
                 "fn=g\n0 9 20 1\n")
    assert parse_callgrind(ir_second) == (30, {"f": 10, "g": 20}, {"f": 20}, {"g": 2})
    for broken in (good.replace("summary: 30", "summary: 31"),
                   good.replace("events: Ir", "events: Dr"),
                   good.replace("events: Ir", "events: Dr Ir"),
                   # a short cost line whose omitted columns break the totals
                   # (short lines with reconciling sums are VALID now):
                   multi.replace("0 10 1 1 1 1 1 1 1 1", "0 1 1"),
                   multi.replace("summary: 30 1 2 3 4 5 6 7 8", "summary: 30 1")):
        try:
            parse_callgrind(broken)
        except Invalid:
            pass
        else:
            raise AssertionError("parse_callgrind accepted invalid raw profile")
    # A2 real cache-sim fragment: real --cache-sim=yes profiles omit TRAILING
    # zero event columns, so pre-fix strict column-count parsing failed on
    # exactly such lines ("P597 slot tools: raw Callgrind profile
    # target/p597-callgrind/cg-wild-sefer-s0.125-cacheyes.out: cost line column
    # count does not match events: 0 9 3 2 1 3 0 1" — CI run 49925549959). The
    # fixture below is the verbatim head (first 200 lines) of the real profile
    # (.rush/p628data/cg-wild-sefer-s0.125-cacheyes.out, read-only evidence,
    # not committed run data). It must parse, totals must add up, and it must
    # really contain the pre-fix failure shape (a short cost line: more than
    # the position column but fewer than 1+9 tokens).
    cs = (HERE / "p597_cachesim_fixture.out").read_text(encoding="utf-8", errors="replace")
    cs_summary, cs_self, cs_call, cs_calls = parse_callgrind(cs, check_summary=False)
    # The head fragment's body is a strict subset of the real run's whole-run
    # costs (the full file's body/totals is 35158588), so it can never equal
    # the whole-run summary 35158590; the real whole-file summary tolerance is
    # proven separately by the production CLI runs on the real profile.
    b = sum(cs_self.values())
    assert cs_summary == 35158590 and 0 < b < cs_summary, (cs_summary, b)
    short_lines = [l for l in cs.splitlines()
                   if l[:1].isdigit() and 1 < len(l.split()) < 1 + 9]
    assert short_lines, "fixture lacks a short (omitted-trailing-zero) cost line"
    # Extra-column strictness retained: MORE columns than declared events is
    # still rejected, exactly as before.
    ten_cols = ("# callgrind format\nevents: " + ev + "\nsummary: 1 1 1 1 1 1 1 1 1\n"
                "fn=f\n0 1 1 1 1 1 1 1 1 1 1\n")
    try:
        parse_callgrind(ten_cols)
    except Invalid:
        pass
    else:
        raise AssertionError("parse_callgrind accepted a cost line with more columns than events")
    # Short-line Ir column correctness: a line whose ONLY value column is Ir
    # (trailing cache columns omitted as zeros) still lands in the Ir column.
    ir_only = ("# callgrind format\nevents: " + ev + "\nsummary: 5 0 0 0 0 0 0 0 0\n"
               "fn=f\n0 5\n")
    assert parse_callgrind(ir_only) == (5, {"f": 5}, {}, {})

    # A3 oracle-reader controls against the REAL captured bench-internals
    # diagnostic output, checked in verbatim as p597_oracle_fixture.json (copy
    # of the read-only .rush/p624data/oracle-sample.json; 23 RESULT lines + one
    # JSON record). The NEW oracle reader must accept it, the OLD strict
    # single-record reader (kept for the timed sample path) must reject it
    # (the exact pre-fix CI failure), and a stray non-RESULT line must be
    # rejected by the new reader.
    fixture = HERE / "p597_oracle_fixture.json"
    rec = read_diagnostic_record(fixture)
    o = validate_oracle(rec["p597_activation_oracle"], "x", "grow64",
                        lambda m: (_ for _ in ()).throw(Invalid(m)))
    assert rec["checksum"] == 2147483648
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            read_single_record(fixture)
    except SystemExit:
        assert "expected exactly one JSON record" in err.getvalue(), err.getvalue()
    else:
        raise AssertionError("old strict single-record reader accepted multi-line diagnostic output")
    with tempfile.TemporaryDirectory() as td:
        stray = Path(td) / "stray.json"
        stray.write_text(fixture.read_text(encoding="utf-8").replace(
            "RESULT run_seg_reserved_delta=", "WARN something\nRESULT run_seg_reserved_delta=", 1),
            encoding="utf-8")
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                read_diagnostic_record(stray)
        except SystemExit:
            assert "WARN something" in err.getvalue(), err.getvalue()
        else:
            raise AssertionError("new oracle reader accepted a stray non-RESULT line")

    bash = os.environ.get("P597_EMUL_BASH")
    if not bash:
        bash = shutil.which("bash") or "bash"
        def is_wsl(b):
            r = subprocess.run([b, "-c", "uname -r"], capture_output=True, text=True)
            return "microsoft" in r.stdout.lower()
        # A bare "bash" on Windows can resolve to WSL's System32 bash, which cannot
        # map drive-letter paths (no cygpath); prefer an msys/git bash when present.
        if is_wsl(bash):
            for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
                if os.path.exists(cand) and not is_wsl(cand):
                    bash = cand
                    break
    repo = str(HERE.parent.parent.parent)
    scratch = os.path.join(repo, "target", "p597-emul-scratch")
    emul = str(HERE / "p597_shell_emul.py").replace("\\", "/")
    # The emulator runs under this same interpreter (no shebang resolution);
    # it converts paths itself for the target bash where needed.
    p = subprocess.run([sys.executable, emul, repo, scratch, bash], text=True, capture_output=True)
    shutil.rmtree(scratch, ignore_errors=True)
    sys.stdout.write(p.stdout)
    if p.stderr.strip():
        sys.stderr.write("emulation stderr (tail):\n" + p.stderr[-4000:] + "\n")
    if p.returncode != 0:
        fail("offline shell emulation failed with rc=" + str(p.returncode))
    print("P597 slot tools selftest: ok (digest selftest + offline shell emulation)")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    q = sub.add_parser("sample")
    q.add_argument("--raw", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--round", type=int, required=True)
    q.add_argument("--comparator", required=True)
    q.add_argument("--position", type=int, required=True)
    q.add_argument("--arm", required=True)
    q = sub.add_parser("oracle")
    q.add_argument("--raw", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--arm", required=True)
    q = sub.add_parser("callgrind")
    q.add_argument("--arm", required=True)
    q.add_argument("--scenario", required=True)
    q.add_argument("--scale", required=True)
    q.add_argument("--cache", required=True)
    q.add_argument("--profile", required=True, help="RAW Callgrind .out (before gzip)")
    q.add_argument("--raw", required=True)
    q = sub.add_parser("provenance")
    q.add_argument("--dir", required=True)
    a = p.parse_args()
    if a.selftest and a.cmd is None:
        try:
            selftest()
            return 0
        except (Invalid, AssertionError) as e:
            print("P597 slot tools selftest: " + str(e), file=sys.stderr)
            return 2
    if a.cmd is None:
        p.print_usage(sys.stderr)
        return 2
    try:
        {"sample": cmd_sample, "oracle": cmd_oracle, "callgrind": cmd_callgrind, "provenance": cmd_provenance}[a.cmd](a)
        return 0
    except Invalid as e:
        fail(str(e))
    except (OSError, KeyError, TypeError) as e:
        fail(str(e))


if __name__ == "__main__":
    sys.exit(main())
