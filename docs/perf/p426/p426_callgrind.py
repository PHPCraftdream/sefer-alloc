#!/usr/bin/env python3
"""P426 strict Callgrind parser + independent window oracle (task #401).

Companion module of `p426_slot_tools.py` (imported by it; run through that
entry point with `python -B -I docs/perf/p426/p426_slot_tools.py <cmd>`.
Stdlib only; no measurement is performed by this module.

PARSER (raw Callgrind text format; real-world shapes per the committed
P380 profile excerpt and P395 §"position-accurate", P253 `cob=`
precedent; real profiles may also be read gzip-compressed, i.e. a path
ending in `.gz` is opened through the stdlib gzip module):
  - header: `version:`, `creator:`, `pid:`, `cmd:`, `part:`, `desc:`,
    `positions:`, `events:`, and `summary:`/`totals:`.
    At least ONE of `summary:`/`totals:` is REQUIRED; a duplicate
    declaration of either is rejected; if BOTH are present they must be
    equal (fail closed at parse time).
  - body: `ob=` sets the caller object context; `cob=` sets the CALLEE
    object context for the NEXT call record (callgrind emits `cob=` only
    when the callee object differs from the caller's; the callee object
    defaults to the caller's object and the `cob=` context is CONSUMED by
    the next call record and reset at every `ob=`/`fn=` boundary; a
    `cob=` line while a call record is pending (cfn= awaiting its cost
    line) is REJECTED, never a silent re-target).
    Call records are keyed by the CALLEE object (`cob=`), distinct from the
    caller `ob=`. `fl=`, `fi=`, `fe=`, `cfi=`, `cfl=`, `event:`, `jump=`,
    `jcnd=` and any other unknown `word=` directive are SKIPPED (never a
    cost; checked AFTER fn=/cfn=/calls= so they cannot swallow a record);
  - `fn=` / `cfn=` accept BOTH compressed forms — `fn=(id) name` /
    `cfn=(id) name` DEFINES the id, a later bare `fn=(id)` / `cfn=(id)`
    selects it (forward references allowed, resolution deferred to EOF) —
    and plain uncompressed `fn=name` / `cfn=name`. There is ONE bind-once
    id namespace for FUNCTION names (fn/cfn share it, exactly as the real
    callgrind writer emits it) and ONE for OBJECT names (ob/cob share it);
    the two are never mixed, so no fn/object id collision can occur. A
    first occurrence `cfn=(id) name` BINDS the id immediately (callgrind
    emits the compressed name on whichever relevant directive occurs
    first), so `cfn=(id) name` followed by a later `fn=(id)` selects the
    same name; any later DIFFERENT rebinding is rejected;
  - a cost line is EXACTLY `<pos_count position tokens> <0..len(events)
    event tokens>`: trailing event counters may be OMITTED and default to
    zero (real callgrind emits e.g. a bare `* *` cost line after
    `jump=`/`jcnd=` lines). Position tokens: decimal, HEX absolute
  - `calls=<n> <exact-position-list>`: an explicit `calls=` record MUST
    carry a target position list of EXACTLY pos_count valid position
    tokens; `calls=<n>` with NO target positions, a count/token mismatch
    (`calls=1 8 9` under `positions: line`), or a malformed position is a
    HARD parse failure. A `calls=` line that is not syntactically valid
    (e.g. `calls=garbage`) is likewise a HARD parse failure, never an
    ignored unknown directive. `calls=` itself is optional after `cfn=`
    (the Callgrind format allows an implicit single call), and the parser
    records whether the count was EXPLICIT: per-record call counts keep the
    implicit 1 for graph/reachability purposes only, but the ORACLE counts
    marker calls AND impl calls from explicit `calls=` records ONLY (see
    check_window / impl_window).
    The cost line following a `calls=` record is the CALLEE's INCLUSIVE
    cost at that call site, never the caller's self cost. The per-site
    inclusive cost is POSITION-SPECIFIC: two call sites to the SAME callee
    each carry their own inclusive cost (they need not be equal, and are
    never equality-checked against each other or any aggregate). Malformed
    pending structure is rejected: a `cfn=` — with or without an explicit
    `calls=` — must be IMMEDIATELY followed by its inclusive cost line, so
    a second `calls=`, an interrupting `cfn=`/`fn=`, a `cob=` re-target of
    the pending record, and pending state at EOF all fail;
  - functions are keyed by (object, name): the same spelling in distinct
    `ob=`/`cob=` objects stays DISTINCT and is never merged.

ORACLE (independent of the judge counters; `check_window`):
  - the marker symbol matches exactly ONE distinct (object, fn name) key;
  - the marker's aggregated parent-side calls value is exactly 1, counted
    from EXPLICIT, successfully parsed `calls=<n> ...` call records whose
    callee is the marker ONLY; an explicit `calls=` record for the marker
    that is absent (a bare `cfn=` marker with no `calls=` line) contributes
    NOTHING (no implicit 1) and therefore fails the == 1 check; multiple
    parent-context records AGGREGATE (two `calls=1` records => 2, which
    fails);
  - toggle-collect containment: every function with POSITIVE self Ir must
    be the marker or REACHABLE from it through call records with
    `calls > 0` (a `calls=0` record never creates reachability);
  - self-Ir sum == `summary:`/`totals:` Ir (tolerance 0);
  - marker INCLUSIVE cost (self + recorded inclusive Ir of its direct
    `calls>0` records) == collected total Ir (tolerance 0); a `calls=0`
    record must carry zero inclusive Ir (a zero-count record cannot
    substantiate any cost). Per-call-site inclusive costs are
    position-specific and are deliberately NOT equality-checked against
    any computed nested callee cost (no full per-call reconciliation is
    claimed);
  - IMPL-CALL SCOPING: `impl_window(profile, marker)` counts EXPLICIT
    `calls=<n> <positions>` records to `find_segment_with_free_impl` from
    callers reachable from the marker (inclusive) ONLY — an impl record
    moved OUTSIDE the marker context never proves presence or a zero
    identity, and a bare `cfn=<impl>` with no `calls=` line contributes
    NOTHING (the implicit 1 is a general call-graph concept only; absence
    of explicit records maps cg_impl_calls to 0).
  - sanity bound: the synthetic-creator exception applies ONLY to the EXACT
    reserved creator constant `callgrind-3.22-synthetic-fixture` AND only
    when the caller explicitly passes allow_synthetic=True (the selftest
    does; `parse`/`digest` of any user-supplied file never do). Otherwise
    the real-profile bound 10^5 <= window Ir <= 10^12 applies. There is NO
    user-controlled substring opt-out: a real file claiming
    `not-synthetic` still gets the real bound. Neither bound is a GO/NO-GO
    threshold — it only catches truncated/corrupt input.
"""

from __future__ import annotations

import gzip
import os
import re

MARKER_PREFIX = "callgrind_free_"
IMPL_SUBSTR = "find_segment_with_free_impl"

# EXACT reserved creator value for synthetic selftest fixtures. Only this
# constant (not a substring!) combined with an explicit allow_synthetic=True
# caller opts out of the real-profile Ir bound.
SYNTHETIC_CREATOR = "callgrind-3.22-synthetic-fixture"

FnKey = tuple  # (object name, fn name)


class Fail(Exception):
    """Any fail-closed deviation."""


def die(msg: str) -> "Fail":
    return Fail(msg)


# ---------------------------------------------------------------------------
# Token grammars
# ---------------------------------------------------------------------------

_POSITION_TOKEN_RE = re.compile(r"^(?:[0-9]+|0[xX][0-9a-fA-F]+|[+-][0-9]+|\*)$")
_EVENT_TOKEN_RE = re.compile(r"^[0-9]+$")   # events: plain non-negative decimal
_CALLS_RE = re.compile(r"^calls=([0-9]+) (.*)$")  # target list REQUIRED
# Compressed form per the format spec: `(digit+)` optionally followed by
# space + name. Names like `(below main)` start with `(` but NOT a digit,
# so they are PLAIN position names, never compressed references.
_CALLGRIND_COMPRESSED_RE = re.compile(r"^\(([0-9]+)\)(?: (.*))?$")
_CALLGRIND_EVENTS_RE = re.compile(r"^events: (.+)$")
_CALLGRIND_SUMMARY_RE = re.compile(r"^(summary|totals): ([0-9]+(?: [0-9]+)*)\s*$")
_CALLGRIND_DIRECTIVE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=(?:\S.*)?$")
_CALLGRIND_BARE_META_RE = re.compile(r"^(event:|desc:)")
_POSITIONS_SPEC_RE = re.compile(r"^[A-Za-z_]+$")
# Unknown `word: value` HEADER metadata keys (optional Callgrind keys and
# arbitrary names) are skipped while the header section is still open.
_CALLGRIND_HEADER_META_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*: ")


class Profile:
    """Parsed view of one raw Callgrind output (one collection window)."""

    def __init__(self):
        self.events: list[str] = []
        self.ir_index: int | None = None
        self.creator: str | None = None
        self.pos_count = 1                   # Callgrind default positions: line
        # Bind-once compressed-id namespaces. The real callgrind writer uses
        # ONE id namespace for FUNCTION names (fn=/cfn=) and ONE for OBJECT
        # names (ob=/cob=); the two are kept strictly separate here so a fn
        # id can never collide with an object id.
        self.fn_ids: dict[str, str] = {}     # fn=/cfn= id -> name (bind once)
        self.ob_ids: dict[str, str] = {}     # ob=/cob= id -> name (bind once)
        self.fn_keys: set = set()            # all (object, fn name) keys seen
        self.self_ir: dict = {}              # FnKey -> self Ir (sum)
        self.records: list = []              # (caller|None, callee, calls,
                                             #  incl, what, explicit_calls)
        self.summary_ir: int | None = None
        self.totals_ir: int | None = None

    @property
    def total_ir(self) -> int:
        """The REQUIRED, internally consistent collected total."""
        return self.summary_ir if self.summary_ir is not None else self.totals_ir

    @property
    def total_self_ir(self) -> int:
        return sum(self.self_ir.values())

    def edges(self) -> dict:
        """caller FnKey -> callee FnKey -> list of (calls, incl) records."""
        out: dict = {}
        for caller, callee, calls, incl, _w, _x in self.records:
            if caller is not None:
                out.setdefault(caller, {}).setdefault(callee, []).append(
                    (calls, incl))
        return out


def current_key_or_none(cur):
    if cur is None:
        return None
    return cur[1] if cur[0] == "key" else ("id", cur[1], cur[2])


def parse_callgrind(path: str) -> Profile:
    """Strict parser for the raw Callgrind text format used by this slot.
    A path ending in `.gz` is read through the stdlib gzip module (read-only
    grammar evidence over committed real profiles; never a measurement)."""
    prof = Profile()
    in_header = True                      # unknown `word:` meta keys are
                                          # skipped only before the body
    current_ob = ""                       # current CALLER object context
    current_cob = None                    # CALLEE object context (`cob=`);
                                          # None == same object as the caller
    current = None    # ("key", FnKey) | ("id", tok, ob) — self-cost scope
    pending_callee = None                 # (tok, callee_ob) — resolved AT EOF
    pending_calls: int | None = None      # calls= seen, awaiting cost line
    pending_what: str | None = None       # location of the pending record
    explicit_calls = False                # calls= seen explicitly for the
                                          # pending record
    deferred_self = []                    # (tok, ob, ir, what) id forward refs

    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="strict") as fh:
        lines = fh.read().splitlines()

    def _bind_id(table, tok, name, where, spec):
        prev = table.get(tok)
        if prev is not None and prev != name:
            raise Fail(
                f"{where}: compressed {spec} id ({tok}) re-bound to {name!r} "
                f"(was {prev!r}); ids bind EXACTLY ONCE"
            )
        table[tok] = name

    def _apply_spec(prof_, tok, table, spec, what):
        """Resolve a `spec=` directive value: `name`, `(id) name` (binds the
        id, bind-once), or bare `(id)` (must already be defined)."""
        cm = _CALLGRIND_COMPRESSED_RE.match(tok)
        if cm is None:
            return tok
        ident, name = cm.group(1), (cm.group(2) or "").strip()
        if name:
            _bind_id(table, ident, name, what, spec)
            return name
        nm = table.get(ident)
        if nm is None:
            raise Fail(
                f"{what}: compressed {spec} id ({ident}) used before definition"
            )
        return nm

    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        what = f"{path}:{lineno}"
        if not line or line.startswith("#"):
            continue
        m = _CALLGRIND_EVENTS_RE.match(line)
        if m:
            if prof.events:
                raise Fail(f"{what}: duplicate events header")
            prof.events = m.group(1).split()
            if "Ir" not in prof.events:
                raise Fail(
                    f"{what}: event header does not declare Ir "
                    f"(events: {' '.join(prof.events)}); refusing to "
                    "interpret non-Ir/unknown event units"
                )
            prof.ir_index = prof.events.index("Ir")
            continue
        m = _CALLGRIND_SUMMARY_RE.match(line)
        if m:
            if prof.ir_index is None:
                raise Fail(f"{what}: summary/totals before events header")
            vals = [int(x) for x in m.group(2).split()]
            if len(vals) != len(prof.events):
                raise Fail(f"{what}: summary width != events width")
            if m.group(1) == "totals":
                if prof.totals_ir is not None:
                    raise Fail(f"{what}: duplicate totals: declaration")
                prof.totals_ir = vals[prof.ir_index]
            else:
                if prof.summary_ir is not None:
                    raise Fail(f"{what}: duplicate summary: declaration")
                prof.summary_ir = vals[prof.ir_index]
            continue
        if line.startswith(("version:", "creator:", "pid:", "cmd:", "part:",
                            "thread:", "desc:", "comment:", "positions:")):
            if line.startswith("creator:"):
                prof.creator = line.split(":", 1)[1].strip()
            elif line.startswith("positions:"):
                spec = line.split(":", 1)[1].split()
                if not spec or any(not _POSITIONS_SPEC_RE.match(t) for t in spec):
                    raise Fail(f"{what}: malformed positions: spec")
                prof.pos_count = len(spec)
            continue
        if line.startswith("ob="):
            # Caller object context (compressed `(id)`, own namespace).
            current_ob = _apply_spec(prof, line[len("ob="):].strip(),
                                     prof.ob_ids, "ob", what)
            current_cob = None      # callee context reset at an ob= boundary
            in_header = False
            continue
        if line.startswith("cob="):
            if pending_callee is not None:
                # A pending call record captured its callee object at the
                # cfn= line; replacing the cob= context before its cost
                # line consumed the record would silently re-target it.
                raise Fail(
                    f"{what}: cob= replaces the pending call record's "
                    f"callee-object context before it was consumed "
                    f"(pending record at {pending_what})"
                )
            # Callee object context for the NEXT call record (shares the
            # ob= object-id namespace). Consumed by the next call record.
            current_cob = _apply_spec(prof, line[len("cob="):].strip(),
                                      prof.ob_ids, "cob", what)
            in_header = False
            continue
        m = _CALLS_RE.match(line)
        if line.startswith("calls=") and m is None:
            raise Fail(
                f"{what}: malformed calls= directive ({line[:40]!r}); an "
                "explicit `calls=` must be `calls=<n> <target positions>` — "
                "EXACTLY pos_count valid position tokens are REQUIRED (a "
                "bare `calls=<n>` with no target positions, a token-count "
                "mismatch, or a malformed position fails; it is never "
                "ignored as an unknown directive"
            )
        if m:
            if pending_callee is None:
                raise Fail(f"{what}: calls= without cfn=")
            if pending_calls is not None:
                raise Fail(
                    f"{what}: second calls= record ({pending_what}) before "
                    "its cost line"
                )
            pending_calls = int(m.group(1))
            explicit_calls = True
            # The target position list is REQUIRED for every explicit
            # `calls=` record (see _CALLS_RE: the group is not optional).
            targets = m.group(2).split()
            if len(targets) != prof.pos_count:
                raise Fail(
                    f"{what}: calls= target positions {len(targets)} != "
                    f"positions {prof.pos_count}"
                )
            for t in targets:
                if not _POSITION_TOKEN_RE.match(t):
                    raise Fail(f"{what}: malformed calls= target {t!r}")
            pending_what = what
            in_header = False
            continue
        if line.startswith("fn="):
            if pending_callee is not None:
                # A pending call record (cfn= with or without an explicit
                # calls=) must be IMMEDIATELY followed by its inclusive
                # cost line; fn= here would silently overwrite the pending
                # caller context.
                raise Fail(
                    f"{pending_what}: pending call record interrupted by "
                    f"{what}"
                )
            tok = line[len("fn="):].strip()
            current_cob = None   # callee object resets at an fn= boundary
            cm = _CALLGRIND_COMPRESSED_RE.match(tok)
            if tok.startswith("("):
                if cm is None:
                    raise Fail(f"{what}: malformed compressed fn=")
                name_tok, name = cm.group(1), (cm.group(2) or "").strip()
                if name:
                    _bind_id(prof.fn_ids, name_tok, name, what, "fn")
                    current = ("key", (current_ob, name))
                    prof.fn_keys.add(current[1])
                else:
                    # Forward reference is ALLOWED: the id's name may be
                    # defined LATER in the file (real Callgrind assigns ids
                    # at first use); resolution is deferred to EOF, but a
                    # later DEFINITION can never RE-bind the id (bind once,
                    # same-name only). Keep the `(id)` token form so the
                    # deferred resolver recognizes the compressed form.
                    current = ("id", f"({name_tok})", current_ob)
            else:
                current = ("key", (current_ob, tok))
                prof.fn_keys.add(current[1])
            in_header = False
            continue
        if line.startswith("cfn="):
            if pending_callee is not None:
                # A pending call record (cfn= with or without an explicit
                # calls=) must be IMMEDIATELY followed by its inclusive
                # cost line; another cfn= here would silently overwrite
                # the pending callee.
                raise Fail(
                    f"{pending_what}: pending call record interrupted by "
                    f"{what}"
                )
            tok = line[len("cfn="):].strip()
            # The callee object is the `cob=` context (default: the caller's
            # object — callgrind emits `cob=` only when the target object
            # differs). A first occurrence `cfn=(id) name` BINDS the id
            # immediately (bind-once in the shared fn/cfn namespace); bare
            # `(id)` forward references resolve at EOF against that single
            # binding.
            callee_ob = current_cob if current_cob is not None else current_ob
            cm = _CALLGRIND_COMPRESSED_RE.match(tok)
            if cm is None:
                pending_callee = (tok, callee_ob)
            elif cm.group(2):
                name = cm.group(2).strip()
                _bind_id(prof.fn_ids, cm.group(1), name, what, "cfn")
                pending_callee = (name, callee_ob)
            else:
                pending_callee = (tok, callee_ob)
            pending_calls = None
            explicit_calls = False
            pending_what = what
            in_header = False
            continue
        if _CALLGRIND_DIRECTIVE_RE.match(line) or \
                _CALLGRIND_BARE_META_RE.match(line):
            # Known no-cost directives (fl=/fi=/fe=/cfi=/cfl=/jump=/jcnd=,
            # event:) and any other unknown `word=` tag: skipped, never a
            # cost. (Checked AFTER fn=/cfn=/calls=/cob= so it can never
            # swallow a cost-bearing record; cost lines start with a
            # position token.) `event:`/`desc:` are header lines and keep
            # the header open for later optional `word: value` keys.
            if not _CALLGRIND_BARE_META_RE.match(line):
                in_header = False
            continue
        if in_header and _CALLGRIND_HEADER_META_RE.match(line):
            # Unknown `word: value` header metadata (optional Callgrind
            # keys, arbitrary tool-specific names): skipped. The missing-Ir
            # check is NOT weakened: `events:` is still parsed above and a
            # header without Ir still fails at EOF.
            continue
        toks = line.split()
        n_ev = len(toks) - prof.pos_count
        if len(toks) >= prof.pos_count and n_ev <= len(prof.events) and \
                all(_POSITION_TOKEN_RE.match(t) for t in toks[:prof.pos_count]) and \
                all(_EVENT_TOKEN_RE.match(t) for t in toks[prof.pos_count:]):
            if prof.ir_index is None:
                raise Fail(f"{what}: cost line before events header")
            # Trailing event counters may be omitted; they default to zero
            # (real callgrind emits e.g. `* *` lines after jump=/jcnd=).
            ir_val = (int(toks[prof.pos_count + prof.ir_index])
                      if len(toks) > prof.pos_count + prof.ir_index else 0)
            if pending_callee is not None:
                prof.records.append((current_key_or_none(current),
                                     pending_callee,
                                     1 if pending_calls is None else pending_calls,
                                     ir_val, what, explicit_calls))
                pending_callee = None
                pending_calls = None
                explicit_calls = False
                pending_what = None
                current_cob = None   # cob= context consumed by the record
            else:
                if current is None:
                    raise Fail(f"{what}: self cost line outside fn= scope")
                if current[0] == "key":
                    key = current[1]
                    prof.self_ir[key] = prof.self_ir.get(key, 0) + ir_val
                else:
                    deferred_self.append((current[1], current[2], ir_val, what))
            in_header = False
            continue
        if len(toks) >= prof.pos_count and \
                all(_POSITION_TOKEN_RE.match(t) for t in toks[:prof.pos_count]):
            raise Fail(
                f"{what}: malformed cost line: event tokens must be plain "
                f"non-negative decimals, exact width "
                f"{prof.pos_count} positions + up to {len(prof.events)} events "
                f"(trailing zero counters may be omitted), "
                f"got {line[:60]!r}"
            )
        raise Fail(f"{what}: unrecognized line: {line[:80]!r}")

    if prof.ir_index is None:
        raise Fail(f"{path}: no events header with Ir found")
    if pending_callee is not None or pending_calls is not None:
        raise Fail(
            f"{path}: pending call record (cfn=/calls= at {pending_what}) "
            "has no cost line before EOF"
        )
    if prof.summary_ir is None and prof.totals_ir is None:
        raise Fail(f"{path}: no summary:/totals: declaration found (at "
                   "least one collected-total line is REQUIRED)")
    if (prof.summary_ir is not None and prof.totals_ir is not None
            and prof.summary_ir != prof.totals_ir):
        raise Fail(
            f"{path}: conflicting collected totals: summary: {prof.summary_ir}"
            f" != totals: {prof.totals_ir}"
        )
    for caller, callee, _calls, _incl, what, _x in prof.records:
        if caller is not None and caller == callee:
            raise Fail(f"{what}: recursive call record unsupported")

    # ---- deferred resolution of compressed ids (forward references) ----
    # Binding happens at the `fn=(id) name` / `cfn=(id) name` line and is
    # bind-once WITHIN the per-spec namespace; bare `(id)` USAGES resolve
    # here against that single binding, so a later conflicting definition
    # can never re-bind an earlier edge. fn and cfn ids share ONE
    # bind-once namespace; ob and cob ids use a separate object namespace.
    def _resolve_tok(tok, ob, where, table):
        m = _CALLGRIND_COMPRESSED_RE.match(tok)
        if m:
            name = table.get(m.group(1))
            if name is None:
                raise Fail(
                    f"{where}: compressed id ({m.group(1)}) used but "
                    "never defined"
                )
            return (ob, name)
        return (ob, tok)

    resolved_records = []
    for caller, callee, calls, incl, what, explicit in prof.records:
        ckey = _resolve_tok(callee[0], callee[1], what, prof.fn_ids)
        if caller is None:
            akey = None
        elif len(caller) == 2:
            akey = caller          # already a resolved FnKey
        else:
            akey = _resolve_tok(caller[1], caller[2], what, prof.fn_ids)
        resolved_records.append((akey, ckey, calls, incl, what, explicit))
    prof.records = resolved_records
    for tok, ob, ir, where in deferred_self:
        key = _resolve_tok(tok, ob, where, prof.fn_ids)
        prof.fn_keys.add(key)
        prof.self_ir[key] = prof.self_ir.get(key, 0) + ir
    # fn_keys: also add keys of every resolved fn=/record endpoint
    for caller, callee, _c, _i, _w, _x in prof.records:
        if caller is not None:
            prof.fn_keys.add(caller)
        prof.fn_keys.add(callee)
    return prof


# ---------------------------------------------------------------------------
# Independent window oracle
# ---------------------------------------------------------------------------

def extract_marker(profile: Profile, marker: str) -> FnKey:
    """Exact-substring match over fn NAMES across (object, name) keys; the
    marker must resolve to exactly ONE distinct key (fail closed on
    absent/ambiguous — uniqueness is verified, not just matches >= 1)."""
    seen: list = []
    for key in sorted(profile.fn_keys):
        if marker in key[1] and key not in seen:
            seen.append(key)
    if len(seen) == 0:
        raise Fail(f"marker symbol absent from profile: {marker}")
    if len(seen) > 1:
        raise Fail(
            f"marker substring matches multiple symbols: {[k[1] for k in seen]}"
            "; the marker must be UNIQUE in the profiled binary's output"
        )
    return seen[0]


def _reachable_keys(profile: Profile, marker: FnKey) -> set:
    """Keys reachable from the marker through call records with calls > 0
    (a calls=0 record never creates reachability)."""
    edges = profile.edges()
    seen: set = set()
    stack = [marker]
    while stack:
        caller = stack.pop()
        for callee, recs in edges.get(caller, {}).items():
            if callee in seen:
                continue
            if any(c > 0 for c, _i in recs):
                seen.add(callee)
                stack.append(callee)
    return seen


def reconcile_zero_calls(profile: Profile) -> None:
    """Zero-call check ONLY: a `calls=0` record must carry ZERO inclusive
    Ir (a zero-count record cannot substantiate any cost). There is
    deliberately NO per-record equality against a computed nested callee
    cost: Callgrind's recorded inclusive cost is PER CALL SITE
    (position-specific; multiple call sites to one callee each carry their
    own site-specific inclusive cost and need not be equal to each other
    or to any aggregate). The exact checks that ARE enforced are the
    self-Ir sum == summary:/totals: and the marker inclusive == collected
    total (see check_window)."""
    for _caller, callee, calls, incl, what, _x in profile.records:
        if calls == 0 and incl != 0:
            raise Fail(
                f"{what}: calls=0 record to {callee[1]!r} carries "
                f"inclusive Ir {incl} != 0 (a zero-count record cannot "
                "substantiate any cost)"
            )


def marker_inclusive_ir(profile: Profile, marker: FnKey) -> int:
    """Marker self Ir plus the recorded inclusive Ir of its direct
    `calls>0` call records."""
    total = profile.self_ir.get(marker, 0)
    for _callee, recs in profile.edges().get(marker, {}).items():
        total += sum(i for c, i in recs if c > 0)
    return total


def check_window(profile: Profile, marker: str, label: str,
                 allow_synthetic: bool = False) -> FnKey:
    """Independent toggle-window oracle (P426 design §5 items 1-3a).

    allow_synthetic=True (selftest fixtures ONLY) permits the EXACT
    reserved synthetic creator constant to lower the Ir sanity bound to
    >10^3. parse/digest of any user-supplied file passes False and applies
    the real 10^5..10^12 bound — there is no user-controlled substring
    opt-out. Returns the resolved marker FnKey."""
    if profile.creator == SYNTHETIC_CREATOR and not allow_synthetic:
        raise Fail(
            f"{label}: profile carries the reserved synthetic-fixture "
            f"creator ({SYNTHETIC_CREATOR!r}) but synthetic fixtures are "
            "only accepted by the selftest path (allow_synthetic=True); "
            "real runs must never produce this creator"
        )
    mkey = extract_marker(profile, marker)
    # Marker calls come ONLY from explicit, successfully parsed `calls=`
    # records whose callee is the marker. A bare `cfn=<marker>` with no
    # `calls=` line contributes NOTHING (no implicit 1); records aggregate
    # across parent contexts (two `calls=1` records => 2, which fails).
    explicit_recs = [
        (_caller, c, _i, _w)
        for _caller, callee, c, _i, _w, explicit in profile.records
        if callee == mkey and explicit and _caller is not None
    ]
    calls = sum(c for _caller, c, _i, _w in explicit_recs)
    if not explicit_recs:
        # Task #401: distinguish "no explicit marker `calls=` record at
        # all" (e.g. a bare `cfn=<marker>` line) from explicit records
        # that aggregate to a wrong count.
        raise Fail(
            f"{label}: marker call record absent: marker {mkey[1]} has NO "
            "explicit `calls=` record inside a caller `fn=` block (a bare "
            "`cfn=` line, or a record outside any caller, contributes "
            "nothing), expected exactly 1"
        )
    if calls != 1:
        raise Fail(
            f"{label}: marker {mkey[1]} has aggregated explicit calls={calls} "
            "across existing explicit `calls=` records (a record with no "
            "explicit `calls=` line contributes nothing), expected exactly 1"
        )
    if profile.self_ir.get(mkey, 0) <= 0:
        raise Fail(
            f"{label}: marker {mkey[1]} carries no self Ir; the toggle "
            "window recorded no instructions inside the marker (fail-closed)"
        )
    # Toggle-collect containment: positive self cost only inside the window.
    reach = _reachable_keys(profile, mkey)
    for key, ir in sorted(profile.self_ir.items()):
        if ir > 0 and key != mkey and key not in reach:
            raise Fail(
                f"{label}: function {key[1]!r} (object {key[0]!r}) has "
                f"positive self Ir={ir} but is NOT the marker and NOT "
                "reachable from it through calls>0 records; under "
                "toggle-collect this cost lies OUTSIDE the collection "
                "window (fail-closed)"
            )
    # Collected total vs self-Ir sum (tolerance 0).
    total = profile.total_ir
    ssum = profile.total_self_ir
    if ssum != total:
        raise Fail(
            f"{label}: inconsistent accounting: sum of per-function self Ir "
            f"({ssum}) != summary:/totals: Ir ({total})"
        )
    # Zero-call check: a calls=0 record must carry zero inclusive Ir.
    # Per-site inclusive costs are position-specific and are deliberately
    # NOT equality-checked against any computed nested callee cost.
    reconcile_zero_calls(profile)
    # Marker inclusive cost must equal the collected total (tolerance 0).
    mincl = marker_inclusive_ir(profile, mkey)
    if mincl != total:
        raise Fail(
            f"{label}: marker {mkey[1]} inclusive Ir (self "
            f"{profile.self_ir.get(mkey, 0)} + inclusive calls>0 records "
            f"{mincl - profile.self_ir.get(mkey, 0)} = {mincl}) != "
            f"collected total Ir ({total})"
        )
    # Sanity bound (NOT a GO/NO-GO threshold; truncated/corrupt input guard).
    # The UPPER bound holds for EVERY profile, synthetic or real; only the
    # LOWER bound is lowered (>10^3) for selftest fixtures via
    # allow_synthetic=True with the EXACT reserved creator.
    if total > 10 ** 12:
        raise Fail(
            f"{label}: sanity bound violated: window Ir {total} > 10^12; "
            "the profile is likely corrupt (this is a sanity bound, not a "
            "performance threshold)"
        )
    if allow_synthetic and profile.creator == SYNTHETIC_CREATOR:
        if total <= 10 ** 3:
            raise Fail(
                f"{label}: synthetic fixture window Ir {total} <= 10^3; "
                "synthetic fixtures must carry realistic-magnitude Ir"
            )
    else:
        if total < 10 ** 5:
            raise Fail(
                f"{label}: real-profile sanity bound violated: window Ir "
                f"{total} is not in [10^5, 10^12]; the profile is likely "
                "truncated or corrupt (this is a sanity bound, not a "
                "performance threshold)"
            )
    return mkey


def impl_window(profile: Profile, marker: FnKey) -> tuple[bool, int]:
    """(present, call count) for the unique find_segment_with_free_impl
    symbol substring, computed from MARKER-WINDOW records ONLY: records
    whose CALLER is the marker or reachable from it (a parent OUTSIDE the
    marker context, even with a `calls=1` record, never contributes calls,
    never proves presence, and never proves a zero identity). ABSENCE MAPS
    TO ZERO: no impl `calls=` record inside the confirmed window means the
    count is 0 — there is NO mandatory-presence requirement; a symbol seen
    only in self-Ir is likewise reported absent with count 0.
    EXPLICIT RECORDS ONLY: like the marker accounting, the impl count is
    summed from explicit `calls=` records ONLY — a bare `cfn=<impl>` with
    no `calls=` line (the format's implicit single call) contributes
    NOTHING here and never proves presence; the implicit 1 remains a
    general call-graph concept (reachability) only."""
    reach = _reachable_keys(profile, marker)
    reach.add(marker)
    names = set()
    present = False
    total = 0
    for caller, callee, calls, _i, _w, explicit in profile.records:
        if not explicit or caller is None or caller not in reach:
            continue
        if IMPL_SUBSTR in callee[1]:
            names.add(callee)
            present = True
            total += calls
    if len(names) > 1:
        raise Fail(f"impl substring matches multiple symbols: "
                   f"{sorted(n[1] for n in names)}")
    return present, total
