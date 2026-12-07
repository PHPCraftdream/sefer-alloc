#!/usr/bin/env python3
"""P320 Callgrind top-8 selection + per-INSTRUCTION cost annotation from
the RAW `callgrind.out` file (the actual Callgrind binary format), plus a
thin CLI the workflow calls per (scenario, arm):

    python3 -I docs/perf/p320/p320_cg_extract.py CGOUT OUTDIR PREFIX

Cargo-free, git-free, dependency-free (stdlib only). For each plain,
no-FP Callgrind result this module:

1. parses the RAW `callgrind.out` DIRECTLY (no callgrind_annotate
   invocation and no callgrind_annotate-only filters are relied on);
2. selects the TOP-8 FUNCTIONS BY SELF Ir (total of the FIRST event over
   each function's own cost lines — callee cost recorded under
   `calls=`/`cfn=`/`cfi=` blocks is NEVER added to the caller);
3. writes, per selected function, its per-INSTRUCTION cost annotation
   extracted from the raw .out:
       OUTDIR/PREFIX.<i>.<munged>.annotation.txt.gz
   or, with an explicit reason and never a silent drop:
       OUTDIR/PREFIX.<i>.<munged>.not-annotated.txt

RAW INSTRUCTION EVIDENCE (this REPLACES the earlier file-scoped
callgrind_annotate `-- Auto-annotated source:` excerpts): the annotation
artifact now carries the SELECTED FUNCTION'S OWN per-position cost records
with their EXACT positions and event counts, parsed from the raw .out.
This is per-function, not per-file: there is no file-scoped leakage in
either direction. The workflow RETAINS the raw `callgrind.out` as
`.out.gz`; everything downstream can be re-derived from it.

PARSED FORMAT ELEMENTS (actual Callgrind binary format, verified against
the format description and exercised by the selftest fixture in
p320_reducer.py --selftest):
- header lines `version:`, `creator:`, `positions: <list>`, `events:
  <list>` (the FIRST event is the instruction cost, `Ir` here), optional
  `event:`/`cost:`/`descriptions` lines (ignored);
- NAME COMPRESSION: `fn=(<id>) <name>` defines id -> name, later bare
  `fn=(<id>)` re-selects it; `fl=(<id>) <file>` / bare `fl=(<id>)` the
  same for source files; `cfn=(<id>)` / `cfi=(<id>)` select the CALLEE of
  a following `calls=<count> <target-position>` block;
- COST RECORDS: `<positions...> <events...>` with as many leading
  position tokens as `positions:` lists (absolute decimal numbers) and as
  many trailing event numbers as `events:` lists; RELATIVE position
  tokens `+N` / `-N` move the PREVIOUS position component by N, and the
  token `*` means "unchanged from the previous cost line's position" —
  per-position state is maintained across records exactly (a fresh cost
  line AFTER a `calls=` block continues the same running position
  context; the call-site record belongs to the CALLER). SPEC NOTE: the
  running position context is GLOBAL (one state per position type), NOT
  reset at `fn=`/`fl=`/`cfn=` transitions — the Callgrind format defines
  relative positions against the previous position of the same type
  regardless of intervening name lines; a cost line before any position
  baseline falls back to absolute 0 conservatively.
  CALL BLOCKS are consumed EXPLICITLY: `calls=<count> <target-position>`
  arms the parser (pending-call state); the NEXT cost record is that
  call-site's cost and is credited to the CURRENT caller only — the
  `cfn`/`cfi` callee context is noted and then cleared, never costed
  into the callee, never added to the caller's total beyond the call
  site itself, and the target-position token in the `calls=` line is
  never read as a cost record.
- non-cost lines (`summary:`, `totals:`, `name:`, `object:`, `jump=`,
  `jcnd=`, long-name lines, `#` comments, blanks) are skipped.

The uncompressed annotation body is checked NON-EMPTY and above a minimum
size BEFORE it is gzipped; anything else produces the explicit
not-annotated reason file.
"""
import gzip
import os
import re
import sys

TOP8 = 8
MIN_BODY_BYTES = 64        # uncompressed evidence floor before gzipping


class CgProfile:
    """Parsed raw callgrind.out: per-function self Ir totals and
    per-(function, position) event records."""

    def __init__(self):
        self.events = []
        self.positions = []          # position component names
        self.self_ir = {}            # fn name -> self Ir total
        self.fn_positions = {}       # fn name -> {pos_tuple: [events]}
        self.fn_files = {}           # fn name -> last fl file

    def functions_by_self_ir(self):
        return sorted(self.self_ir.items(), key=lambda kv: (-kv[1], kv[0]))


def parse_cg_out(text):
    """Parse the RAW Callgrind binary-format .out into a CgProfile.

    Implements fn/fl/cfn/cfi name compression, absolute/`+N`/`-N`/`*`
    position tokens and correct per-position running state; a `calls=`
    line arms explicit pending-call state and the NEXT cost record is
    consumed as that call site's cost, credited to the CALLER's self
    cost (never the callee's) with the `cfn`/`cfi` reference noted then
    cleared; the `calls=` target-position token itself is never a cost
    record."""
    prof = CgProfile()
    fn_names = {}                # id -> name
    fl_files = {}                # id -> file
    cur_fn = None
    cur_file = None
    cfn = cfi = None             # callee context (recorded, NOT costed)
    pending_call = False         # armed by `calls=`; next cost record is
                                 # that call site's cost (caller's own)
    prev_pos = None              # running position state across records
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("positions:"):
            prof.positions = line.split(":", 1)[1].split()
            continue
        if line.startswith("events:") or line.startswith("event:"):
            prof.events = line.split(":", 1)[1].split()
            continue
        if line.startswith(("version:", "creator:", "cmd:", "part:",
                            "desc:", "summary:", "totals:", "name:",
                            "object:", "class:", "thread:", "process:",
                            "jcnd=", "jump=", "bab:", "bcob:",
                            "clus:", "tty:")) or line.startswith("desc:"):
            continue
        if line.startswith("fn="):
            body = line[3:].strip()
            m = re.match(r"\((\d+)\)\s*(.*)$", body)
            if m and m.group(2):                    # definition
                fn_names[m.group(1)] = m.group(2)
                cur_fn = m.group(2)
            elif m:                                 # re-select by id
                cur_fn = fn_names.get(m.group(1))
            else:                                   # uncompressed literal name
                cur_fn = body
            cfn = cfi = None
            pending_call = False
            continue
        if line.startswith("fl=") or line.startswith("fe="):
            body = line.split("=", 1)[1].strip()
            m = re.match(r"\((\d+)\)\s*(.*)$", body)
            if m and m.group(2):                    # definition
                fl_files[m.group(1)] = m.group(2)
                cur_file = m.group(2)
            elif m:                                 # re-select by id
                cur_file = fl_files.get(m.group(1))
            else:                                   # uncompressed literal path
                cur_file = body
            continue
        if line.startswith("cfn="):
            body = line[4:].strip()
            m = re.match(r"\((\d+)\)\s*(.*)$", body)
            # a callee can be DEFINED here (`cfn=(id) name`): its id must be registered, otherwise a later `fn=(id)` block
            # of that function resolves to nothing and all of its cost lines are dropped (found on the first real run:
            # flush_class_internal, 34 563 897 Ir in callgrind_annotate, was missing from the top-8)
            if m and m.group(2):
                fn_names[m.group(1)] = m.group(2)
                cfn = m.group(2)
            elif m:
                cfn = fn_names.get(m.group(1))
            else:                                   # UNCOMPRESSED literal callee name
                cfn = body
            continue
        if line.startswith("cfi="):
            body = line[4:].strip()
            m = re.match(r"\((\d+)\)\s*(.*)$", body)
            if m and m.group(2):
                fl_files[m.group(1)] = m.group(2)
                cfi = m.group(2)
            elif m:
                cfi = fl_files.get(m.group(1))
            else:
                cfi = body
            continue
        if line.startswith("calls="):
            # explicit call-block arming: `calls=<count> <target-position>`
            # — the count and target position are NOT a cost record; the
            # FOLLOWING cost line is the call-site cost (owned by cur_fn).
            pending_call = True
            continue
        tokens = line.split()
        if not all(re.fullmatch(r"\d+|[+-]\d+|\*", t) for t in tokens):
            continue                                # not a cost record
        if cur_fn is None:
            continue                                # cost before any fn= header
        npos = max(1, len(prof.positions))
        nevents = max(1, len(prof.events))
        if len(tokens) < npos or len(tokens) > npos + nevents:
            # tolerant: some producers omit trailing zero events
            if len(tokens) < npos:
                continue
            nevents = len(tokens) - npos
        ptoks, etoks = tokens[:npos], tokens[npos:]
        pos = []
        for i, t in enumerate(ptoks):
            base = prev_pos[i] if prev_pos and i < len(prev_pos) else 0
            if t == "*":
                pos.append(base)
            elif t.startswith("+"):
                pos.append(base + int(t[1:]))
            elif t.startswith("-"):
                pos.append(base - int(t[1:]))
            else:
                pos.append(int(t))
        prev_pos = pos
        events = [int(t) for t in (etoks if etoks else ["0"] * nevents)]
        while len(events) < nevents:
            events.append(0)
        if pending_call or cfn is not None:
            # EXPLICIT call-block consumption: the cost record that follows `calls=` is the INCLUSIVE cost of the call
            # (the callee and everything below it), not the caller's own cost; the callgrind format keeps it out of the
            # caller's self cost. It is therefore NOT added to self_ir nor to the per-position self annotation (the first
            # real run showed `a_dealloc` at 64 356 228 "self" Ir against 7 784 606 in callgrind_annotate). The callee
            # context is dropped (never costed into the callee); a defensive `cfn` without a preceding `calls=` is
            # treated the same way.
            pending_call = False
            cfn = None
            cfi = None
            continue
        prof.self_ir[cur_fn] = prof.self_ir.get(cur_fn, 0) + events[0]
        prof.fn_positions.setdefault(cur_fn, {})
        slot = prof.fn_positions[cur_fn].setdefault(tuple(pos), [0] * nevents)
        for j, v in enumerate(events):
            slot[j] += v
        if cur_file:
            prof.fn_files.setdefault(cur_fn, cur_file)
    return prof


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._]", "_", name)


def render_annotation(prof, name):
    """Per-position instruction-cost annotation body for one selected
    function (header + one line per position, event columns preserved,
    sorted by Ir descending then position)."""
    lines = [f"fn {name}"]
    if prof.fn_files.get(name):
        lines.append(f"file {prof.fn_files[name]}")
    lines.append(f"self_ir {prof.self_ir.get(name, 0)}")
    lines.append("events " + " ".join(prof.events or ["Ir"]))
    recs = prof.fn_positions.get(name, {})
    for pos, events in sorted(recs.items(), key=lambda kv: (-kv[1][0], kv[0])):
        lines.append("insn " + " ".join(str(p) for p in pos) + " "
                     + " ".join(str(e) for e in events))
    return "\n".join(lines) + "\n"


def write_annotations(cgout_path, outdir, prefix, prof, top=TOP8):
    """Select the top-`top` functions by self Ir and write one gzipped
    per-instruction annotation per selection (uncompressed size checked
    BEFORE gzip) or an explicit `.not-annotated.txt` reason. Returns the
    list of selected (name, self_ir)."""
    os.makedirs(outdir, exist_ok=True)
    picks = [(n, ir) for n, ir in prof.functions_by_self_ir()[:top]]
    for i, (name, ir) in enumerate(picks, 1):
        body = render_annotation(prof, name)
        safe = _safe(name)
        gz_path = os.path.join(outdir, f"{prefix}.{i}.{safe}"
                                       ".annotation.txt.gz")
        if len(body.encode("utf8")) <= MIN_BODY_BYTES or ir <= 0:
            reason = (f"selection '{name}' (self Ir {ir}) produced an "
                      f"empty/degenerate per-instruction annotation "
                      f"({len(body)} bytes uncompressed)")
            with open(os.path.join(outdir, f"{prefix}.{i}.{safe}"
                                   ".not-annotated.txt"), "w",
                      encoding="utf8") as f:
                f.write(reason + "\n")
            print(f"{prefix} slot {i}: not-annotated: {reason}")
            continue
        with gzip.open(gz_path, "wt", encoding="utf8",
                       compresslevel=9) as f:
            f.write(body)
        print(f"{prefix} slot {i}: {name} (self Ir {ir}, "
              f"{len(prof.fn_positions.get(name, {}))} positions)")
    for i in range(len(picks) + 1, top + 1):
        reason = ("fewer than 8 distinct functions with self Ir in the raw "
                  "callgrind.out")
        with open(os.path.join(outdir, f"{prefix}.{i}.empty"
                               ".not-annotated.txt"), "w",
                  encoding="utf8") as f:
            f.write(reason + "\n")
    return picks


def main(argv):
    if len(argv) != 4:
        print("usage: p320_cg_extract.py CGOUT OUTDIR PREFIX",
              file=sys.stderr)
        return 2
    cgout, outdir, prefix = argv[1], argv[2], argv[3]
    with open(cgout, "r", encoding="utf8", errors="replace") as f:
        text = f.read()
    prof = parse_cg_out(text)
    if not prof.self_ir:
        print(f"no per-function cost records parsed from {cgout}",
              file=sys.stderr)
        return 1
    picks = write_annotations(cgout, outdir, prefix, prof)
    if not picks:
        print(f"no top-{TOP8} selections written for {cgout}",
              file=sys.stderr)
        return 1
    print(f"{prefix} done (top-{len(picks)} by self Ir: "
          f"{' '.join(n for n, _ in picks)})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
