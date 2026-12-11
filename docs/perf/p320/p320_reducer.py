#!/usr/bin/env python3
"""P320 profiling-slot reducer. Cargo-free, git-free, dependency-free: reads
only the raw JSONL files (raw or .gz, written by
docs/perf/p320/p320_driver.py via posix_spawn/wait4), machine.txt NEXT TO
the timed raw file, the OPTIONAL aggregated folded-stack directory and the
OPTIONAL saved `perf report` stdio tables. Never invokes cargo/git.

machine.txt (`Key: value`, strict): git HEAD, rustc, cpu
`<model> (<n> logical cores)` (host class matched CASE-INSENSITIVELY:
`amd` -> AMD, `intel` -> Intel, anything else -> undetermined; the class is
descriptive here — this slot has no preregistered decision rule), os,
`THP enabled:` RAW readback line, e.g. `always [madvise] never` (exactly one
bracket group, token always | madvise | never — the ONE shared rule of
docs/perf/p318/thp_mode.py, inlined verbatim here so the slot stays a
four-file deliverable), optional `THP defrag:`, exactly ONE
`plain binary sha256:` and ONE `fp binary sha256:` (64 hex — these two
remain strictly one-each; every OTHER key tolerates repeated IDENTICAL
lines and rejects CONFLICTING duplicates), and
`sampling: yes` or `sampling: no (<reason>)`. When sampling is `no`, a
NON-EMPTY `perf_fallback.txt` next to machine.txt is REQUIRED and its
reason is quoted verbatim in the report (explicit cpu-clock -> Callgrind
fallback; the report then says PROFILE UNAVAILABLE distinctly and no
sampling tables are produced).

CLI: <timed-raw.jsonl[.gz]> [--profile <profiled-raw.jsonl[.gz]>]
[--folded DIR] [--reports DIR] [--annotate DIR] [--objdump DIR]
[--cg-annotate DIR] --report report.md [--csv summary.csv] [--check];
--sum-folded OUT INPUT... (deterministic summation of folded-stack files:
dict stack -> summed count, stacks sorted, written to OUT);
--collapse-script OUT INPUT... (cargo-free collapse of one or more SAVED
`perf script` outputs — the archived per-run GROUND TRUTH with the DSO
column — into a folded file; `[kernel.kallsyms]` frames are mapped into
the folded stacks with the `_[k]` marker here, NOT by an assumed inferno
kernel annotation option); or --selftest.
--check re-reduces and byte-compares the freshly built report/CSV against
the existing files WITHOUT overwriting.

TWO campaigns, NEVER mixed (both validated against the SAME schedule —
16 reps x 6 scenarios x 2 paired arms = 192 records, per-cell balanced
ABBA/BAAB by rep parity, seed=1 scale=1, control grow1k):
- the TIMED input (positional argument): bare judge runs of the PLAIN build
  (every record bin_sha256 == machine.txt `plain binary sha256:`,
  profiled == false, no perf fields). These ns_per_op medians are the clean
  campaign times.
- the --profile input: cpu-clock-sampled runs of the FP build (every
  record profiled == true, bin_sha256 == `fp binary sha256:`, perf_argv ==
  `perf record -F 1999 -e cpu-clock --call-graph fp -o <data> -- <judge>`
  (the -F 1999 request itself is validated),
  and exactly one DISTINCT `<scenario>-<arm>.<rep>.perf.data` basename per
  launch — 16 per scenario x arm). Their ns_per_op are measured UNDER
  sampling (profiling overhead) and are reported SEPARATELY, labelled as
  profiled, never mixed into or compared with the timed table.

Integrity checks (hard failures): record count/schedule/order; one
appropriate binary sha per campaign; exit 0, nonzero wait4 CPU, stdout =
one `{`-line whose parse equals the nested `data`, the MANDATORY judge
base keys {scenario,arm,seed,scale,ops,ns_per_op,peak_rss,end_rss,
checksum} with types (EXTRAS ALLOWED and preserved verbatim — the actual
emit in examples/g1_wild_judge/enabled.rs adds pool_req, pool_res,
thp_req, thp_res, thp_hinted, anon_huge_peak, anon_huge_end, user_ms,
kernel_ms, faults and cfg-gated extras),
scenario/arm/seed=1/scale=1 echo, finite positive ns_per_op, non-negative
integers elsewhere; PAIR CHECKSUM equality of sefer and mi for every
(rep, scenario) in EACH campaign (same seeded op sequence); and PER-CELL
POSITION BALANCE: each scenario cell carries exactly 16 records with each
arm exactly 8 times at position 0 and 8 at position 1 (an imbalance is a
hard rejection; the driver validates the same semantics, and profiled
`perf_argv` validation — ABSOLUTE judge path after `--`, basename =
record bin, suffix exactly scenario arm seed scale — is OWNED by
p320_driver.validate_perf_argv and called from here).

Folded stacks (--folded DIR): per cell `<scenario>-<arm>.folded.txt` — the
AGGREGATE of that cell's 16 per-launch collapsed stacks (the workflow
archives each per-run `perf script` output as GROUND TRUTH, collapses it
with THIS FILE's `--collapse-script` (kernel frames marked `_[k]` from
the DSO column — no inferno kernel annotation option is assumed) and
canonicalises with `--sum-folded` (dict stack -> summed count, sorted
stacks) BEFORE any flamegraph/diff rendering). A stack line is
`frame;frame;frame count` with the LEAF frame LAST; kernel frames carry
the `_[k]` marker appended by our collapse path. Per cell the reducer
parses this file and PRINTS:
  - sample total, unresolved (`[unknown]`, case-insensitive) SAMPLES with
    an unknown LEAF frame, TOTAL FRAMES and UNKNOWN FRAME OCCURRENCES
    (every frame occurrence, not stacks containing any unknown), with a
    WARNING when unknown_frames / total_frames > 10% — both fractions
    (frame share AND leaf-sample share) are reported separately;
  - the user vs kernel leaf-frame share and the
    page-fault-path sample share (any frame matching the kernel fault
    handlers handle_mm_fault / do_page_fault / handle_pte_fault /
    exc_page_fault / do_user_addr_fault …);
  - the top-25 SELF-TIME symbol table (a symbol's self time is its count
    as LEAF frame): sample count, % of all samples, and the user / kernel
    split of that symbol's leaf samples, each as % of all samples.
Saved perf report tables (--reports DIR): `<scenario>-<arm>.report.txt`
(perf report --stdio --no-children --sort dso,symbol --percent-limit 0
-g none) are PARSED (Overhead% / dso / symbol rows) and their per-cell top
rows are printed next to the folded-derived table — including the
`[kernel.kallsyms]` rows. The saved annotate/objdump/Callgrind top-8
artifact directories (--annotate / --objdump / --cg-annotate) are also
CONSUMED, not merely listed: the gzipped per-symbol text excerpts are
gunzipped and parsed (format-tolerant, positive and negative markers
resolved from the directory listing) and per cell the reducer reports
counts of present/missing annotated and disassembled symbols plus the
derived numeric top-instruction / per-line sample ratios where the saved
format carries them (perf annotate per-instruction percent, Callgrind
RAW per-instruction evidence: per selected function the self Ir total
and the per-position instruction cost records extracted from the raw
callgrind.out by p320_cg_extract.py — file-scoped callgrind_annotate
auto-annotation excerpts are NO LONGER produced or parsed). Data
only — no conclusions are drawn anywhere.

Statistics (computed in code, never hand-typed): per scenario x arm
medians over the 16 timed runs (ns_per_op, ops, maxrss, minflt, majflt);
per scenario the per-rep PAIRED log ratio sefer/mi of TIMED ns_per_op,
geometric mean with a 95% two-sided Student-t interval (df 15, t table
inlined for df 1..16). Report: Markdown + deterministic summary CSV;
--check byte-compares both.

--selftest builds its positive fixture by the DRIVER's own
`p320_driver.build_record` (timed AND profiled campaigns), validates each
fixture record with the DRIVER's own `validate_record` first and then runs
the FULL
pipeline — parse_identity + validate_records + pair_checksum_check on both
campaigns, folded parsing, perf-report parsing, annotate/objdump/Callgrind artifact parsing (gzipped fixtures in the
actual saved formats; the Callgrind fixture is a RAW callgrind.out in the
actual binary format exercised through p320_cg_extract.py), kernel
attribution from an archived perf-script fixture, report + CSV built
twice and byte-compared — and prints the fixture's grow64 tables; the negative
controls (count/order/hash/checksum/echo/THP/sampling/fallback/profile/
position-balance/perf_argv violations) must all be rejected. No launches, ever.
"""
import argparse
import csv
import gzip
import io
import json
import math
import os
import re
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p320_driver      # ONE shared record constructor + validator + constants
import p320_cg_extract  # RAW callgrind.out parser (top-8 by self Ir + per-insn cost)

REPS = p320_driver.REPS
SCENARIOS = p320_driver.SCENARIOS
CONTROL = p320_driver.CONTROL
ARMS = p320_driver.ARMS
UNRESOLVED_WARN = 0.10
TOP_SYMBOLS = 25
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
CPU_RE = re.compile(r"^(.*) \((\d+) logical cores\)$")
PERF_DATA_RE = re.compile(
    r"(" + "|".join(SCENARIOS) + r")-(sefer|mi)\.(\d+)\.perf\.data\Z")
REPORT_ROW_RE = re.compile(r"^\s*([0-9]+\.[0-9]+)%\s+(\S+)\s+(.+?)\s*$")
TOP8 = 8
# Saved top-8 artifact filename formats (workflow names, cell -> slot ->
# munged symbol): `<cell>.<i>.<safe>.txt.gz` for perf annotate and objdump,
# `cg_<cell>.<i>.<safe>.annotation.txt.gz` for Callgrind top-8 excerpts.
# Negative markers keep the same stem with a `.not-annotated.txt` /
# `.not-found.txt` suffix (the munged middle component is matched by `.+`,
# so the scanner never depends on the shell's sanitisation).
# perf annotate --stdio per-instruction percent: `  41.67 :   4: push %rbp`
# (some perf versions omit the colon: `  41.67   4: push %rbp`).
ANNO_PCT_RE = re.compile(r"^\s*([0-9]+\.[0-9]+)\s*(?::|\s+[0-9a-fA-F]+:)")
# objdump disassembly: instruction lines are indented hex address + colon;
# a symbol section header is `<addr> <name>:`.
OBJDUMP_INSN_RE = re.compile(r"^\s+[0-9a-fA-F]+:")
OBJDUMP_SYM_RE = re.compile(r"^([0-9a-fA-F]+) <(.+)>:$")
# Callgrind evidence is now the RAW callgrind.out parsed by
# p320_cg_extract.py (top-8 by SELF Ir + exact per-position cost records,
# written as `fn`/`file`/`self_ir`/`events`/`insn <positions> <events>`
# annotation artifacts) — NO callgrind_annotate flat/auto-annotation
# parser exists here any more.
# Two-sided 95% Student-t critical values, df = n_pairs - 1, n = 2..16.
T95_BY_DF = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
             7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
             13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120}
THP_TOKENS = ("always", "madvise", "never")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_FOLDED_RE = re.compile(r"^(.*)[ \t](\d+)$")
FAULT_FRAMES = ("handle_mm_fault", "__handle_mm_fault", "do_page_fault",
                "__do_page_fault", "handle_pte_fault", "exc_page_fault",
                "do_user_addr_fault")


# ── parsing ──────────────────────────────────────────────────────────────────
def parse_thp_token(raw):
    """The ONE shared THP rule (docs/perf/p318/thp_mode.py, inlined): exactly
    one bracket group, token in THP_TOKENS; ValueError otherwise."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"THP raw line must be a non-empty string, got {raw!r}")
    groups = _BRACKET_RE.findall(raw)
    if not groups:
        raise ValueError(f"THP raw line has no bracketed active mode: {raw!r}")
    if len(groups) != 1:
        raise ValueError(f"THP raw line must have exactly one bracket group, "
                         f"got {groups!r} in {raw!r}")
    token = groups[0]
    if token not in THP_TOKENS:
        raise ValueError(f"THP active token {token!r} not in {THP_TOKENS}")
    return token


def parse_jsonl(path):
    opener = gzip.open if path.endswith(".gz") else open
    recs = []
    with opener(path, "rt", encoding="utf8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{i + 1}: {e}")
    return recs


def host_class(cpu):
    """Case-insensitive host class from the machine.txt cpu line."""
    low = cpu.lower()
    if "amd" in low:
        return "AMD"
    if "intel" in low:
        return "Intel"
    return None


def parse_identity(path):
    """Strict machine.txt: required identity lines, bracketed active THP
    mode (shared rule), exactly one plain and one fp binary sha256, and the
    `sampling:` line; `no` requires a non-empty perf_fallback.txt beside it.
    Optional `inferno-*:` version lines use DISTINCT keys (one per command)
    so they cannot collide as duplicate keys."""
    id_ = {}
    shas = {}
    with open(path, "r", encoding="utf8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9][A-Za-z0-9 -]*): (.*)$", line.rstrip("\n"))
            if not m:
                continue
            key = m.group(1).lower().replace(" ", "_").replace("-", "_")
            val = m.group(2)
            if key in ("plain_binary_sha256", "fp_binary_sha256"):
                assert SHA_RE.fullmatch(val), \
                    f"{path}: {key.replace('_', ' ')} must be 64 hex, got {val!r}"
                assert key not in shas, \
                    f"{path}: duplicate {key.replace('_', ' ')}"
                shas[key] = val
                continue
            # Repeated IDENTICAL values are tolerated (shell redirection or
            # a re-sourced profile can duplicate a line verbatim);
            # CONFLICTING values are a hard error. Binary hashes above stay
            # strictly exactly-one-each.
            if key in id_:
                assert id_[key] == val, \
                    f"{path}: conflicting duplicate {key.replace('_', ' ')}: " \
                    f"{id_[key]!r} vs {val!r}"
                continue
            id_[key] = val
    for k in ("git_head", "rustc", "cpu", "os", "thp_enabled", "sampling"):
        assert k in id_, f"{path}: missing `{k.replace('_', ' ')}:` line"
    assert set(shas) == {"plain_binary_sha256", "fp_binary_sha256"}, \
        f"{path}: expected exactly one plain and one fp binary sha256, got {sorted(shas)}"
    id_["plain_binary_sha256"] = shas["plain_binary_sha256"]
    id_["fp_binary_sha256"] = shas["fp_binary_sha256"]
    m = CPU_RE.match(id_["cpu"])
    assert m, f"{path}: cpu line must be `<model> (<n> logical cores)`, got {id_['cpu']!r}"
    id_["thp_mode_raw"] = id_["thp_enabled"]
    id_["thp_mode"] = parse_thp_token(id_["thp_mode_raw"])
    assert id_["sampling"].split("(")[0].strip().lower() in ("yes", "no"), \
        f"{path}: sampling line must start with yes or no, got {id_['sampling']!r}"
    id_["sampling"] = id_["sampling"].split("(")[0].strip().lower()
    id_["host"] = host_class(id_["cpu"])
    id_["fallback"] = None
    if id_["sampling"] == "no":
        fb = os.path.join(os.path.dirname(os.path.abspath(path)),
                          "perf_fallback.txt")
        assert os.path.isfile(fb), \
            f"{path}: sampling is `no` but {fb} (explicit fallback reason) is missing"
        with open(fb, "r", encoding="utf8") as f:
            reason = f.read().strip()
        assert reason, f"{fb}: the fallback reason must be non-empty"
        id_["fallback"] = reason
    return id_


# ── validation ───────────────────────────────────────────────────────────────
def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and v != float("inf"))


def validate_records(recs, id_, profiled):
    """Schedule + integrity validation of ONE campaign (timed or profiled);
    returns the records. Hard SystemExit/AssertionError on any violation.
    Schedule: 16 reps x 6 scenarios x 2 arms = 192 records; scenario list
    rotated by (rep-1) % 6 (warm-up balance only); per-cell arm order by
    REP PARITY (odd reps sefer first, even reps mi first, for EVERY
    scenario independently), so each cell carries exactly 16 records with
    each arm 8 times at position 0 and 8 at position 1 — validated here
    and rejected on imbalance. Judge JSON validation and profiled
    perf_argv validation are the DRIVER's own functions
    (p320_driver.validate_judge_data / validate_perf_argv), so this
    mirrors the campaign exactly."""
    want = REPS * len(SCENARIOS) * len(ARMS)
    assert len(recs) == want, f"expected exactly {want} records, got {len(recs)}"
    perf_names = set()
    cell_counts = {}             # (scenario, arm, pos) -> record count
    idx = 0
    for rep in range(1, REPS + 1):
        order = p320_driver.scenario_order(rep)
        for scenario in order:
            arms = p320_driver.pair_order(scenario, rep)
            for pos, arm in enumerate(arms):
                where = f"record {idx + 1} ({scenario}/{arm} rep {rep} pos {pos})"
                rec = recs[idx]
                idx += 1
                assert isinstance(rec, dict), f"{where}: not an object"
                assert rec.get("family") == "p320", f"{where}: family mismatch"
                assert rec["scenario"] == scenario, \
                    f"{where}: scenario {rec['scenario']!r} out of schedule"
                assert rec["arm"] == arm, \
                    f"{where}: arm {rec['arm']!r} breaks the per-cell " \
                    f"rep-parity pair order ({arms[0]} first in {scenario} " \
                    f"on rep {rep})"
                assert rec["pair"] == ("AB" if rep % 2 == 1 else "BA"), \
                    f"{where}: pair label {rec['pair']!r} wrong"
                assert rec["rep"] == rep and rec["pos"] == pos, \
                    f"{where}: rep/pos {rec['rep']!r}/{rec['pos']!r} out of order"
                assert rec["order"] == ",".join(order), \
                    f"{where}: order echo {rec['order']!r} != rotated manifest"
                assert rec["exit"] == 0, f"{where}: exit {rec['exit']}"
                ru = rec["rusage"]
                assert _num_pos(ru["utime_s"]) or _num_pos(ru["stime_s"]), \
                    f"{where}: zero wait4 CPU"
                for k in ("minflt", "majflt", "maxrss_kb"):
                    assert isinstance(ru[k], int) and ru[k] >= 0, \
                        f"{where}: bad rusage {k}"
                assert ru["maxrss_kb"] > 0, f"{where}: maxrss must be positive"
                assert rec["profiled"] is profiled, \
                    f"{where}: profiled flag {rec['profiled']!r} != {profiled}"
                if profiled:
                    assert rec["bin_sha256"] == id_["fp_binary_sha256"], \
                        f"{where}: profiled record sha != machine fp binary sha"
                    name = rec["perf_data"]
                    assert name and PERF_DATA_RE.fullmatch(name), \
                        f"{where}: perf_data {name!r} must be " \
                        f"<scenario>-<arm>.<rep>.perf.data"
                    assert name not in perf_names, \
                        f"{where}: duplicate perf_data {name!r} — each of the " \
                        f"{REPS} launches per cell needs its OWN perf.data"
                    p320_driver.validate_perf_argv(rec["perf_argv"],
                                                   rec["argv"], rec, where)
                    perf_names.add(name)
                else:
                    assert rec["bin_sha256"] == id_["plain_binary_sha256"], \
                        f"{where}: bin_sha256 {rec['bin_sha256']!r} != machine " \
                        f"plain binary sha256"
                    assert not rec["perf_data"] and not rec["perf_argv"], \
                        f"{where}: timed record carries perf fields"
                data = rec["data"]
                jlines = [l for l in rec["stdout"].splitlines()
                          if l.strip() and l.startswith("{")]
                assert len(jlines) == 1, \
                    f"{where}: stdout must contain exactly one {{-line"
                assert json.loads(jlines[0]) == data, \
                    f"{where}: stdout parse is not equal to the nested data"
                p320_driver.validate_judge_data(data, rec, where)
                cell_counts[(scenario, arm, pos)] = \
                    cell_counts.get((scenario, arm, pos), 0) + 1
    if profiled:
        assert len(perf_names) == want, \
            f"expected {want} distinct perf.data names, got {len(perf_names)}"
    half = REPS // 2
    for scenario in SCENARIOS:
        for arm in ARMS:
            cell_total = sum(cell_counts.get((scenario, arm, p), 0)
                             for p in (0, 1))
            assert cell_total == REPS, \
                f"{scenario}/{arm}: expected {REPS} records in the cell, " \
                f"got {cell_total}"
            for p in (0, 1):
                c = cell_counts.get((scenario, arm, p), 0)
                assert c == half, \
                    f"{scenario}/{arm}: arm position balance broken — " \
                    f"{c} records at position {p}, expected exactly {half} " \
                    f"(of {REPS})"
    return recs


def pair_checksum_check(recs):
    """Per (rep, scenario): sefer checksum == mi checksum (same seeded op
    sequence). Returns the list of failures (must be empty)."""
    bad = []
    pairs = {}
    for rec in recs:
        pairs.setdefault((rec["rep"], rec["scenario"]), {})[rec["arm"]] = \
            rec["data"]["checksum"]
    for (rep, scenario), ck in sorted(pairs.items()):
        if len(ck) != 2 or ck["sefer"] != ck["mi"]:
            bad.append(f"rep {rep} {scenario}: checksums {ck} differ")
    return bad


# ── folded stacks ────────────────────────────────────────────────────────────
def _is_unknown_frame(fr):
    f = fr.strip().lower()
    return f == "[unknown]" or f.startswith("[unknown]")


def _is_kernel_frame(fr):
    f = fr.strip().lower()
    return f.endswith("[k]") or "_[k]" in f or "[kernel." in f \
        or f.startswith("[kernel")


def _is_fault_frame(fr):
    f = fr.strip().lower()
    return any(p in f for p in FAULT_FRAMES)


def _frame_name(fr):
    return re.sub(r"(_\[k\]|\[k\])$", "", fr.strip()).strip()


def frame_unknown_warn(f):
    """Pure warn predicate: >10% of ALL FRAME OCCURRENCES are unknown
    (`[unknown]`, any position). This is deliberately the FRAME share, NOT
    the leaf-sample share — the two fractions differ (one unknown frame
    deep in a stack does not make the leaf unknown), and the selftest
    checks both a fixture where they differ AND the boundary itself."""
    if not f.get("total_frames"):
        return False
    return f["unknown_frames"] / f["total_frames"] > UNRESOLVED_WARN


def parse_folded(path):
    """Parse a folded (stackcollapse) file: per-leaf-symbol self-time counts
    with the user/kernel split, sample totals, UNKNOWN accounting (unknown
    FRAME OCCURRENCES over every frame — not stacks containing any
    unknown — and separately samples whose LEAF frame is unknown), and
    fault-path sample counts. Leaf frame LAST on each `frame;frame count`
    line."""
    total = unresolved = fault = frames_user = frames_kernel = 0
    total_frames = unknown_frames = 0
    leaves = {}
    with open(path, "r", encoding="utf8", errors="replace") as f:
        for line in f:
            m = _FOLDED_RE.match(line.rstrip("\n"))
            if not m:
                continue
            n = int(m.group(2))
            frames = [x for x in m.group(1).split(";") if x.strip()]
            if not frames:
                continue
            total += n
            total_frames += n * len(frames)
            unknown_frames += n * sum(_is_unknown_frame(x) for x in frames)
            if _is_unknown_frame(frames[-1]):
                unresolved += n          # unknown LEAF sample only
            if any(_is_fault_frame(x) for x in frames):
                fault += n
            leaf = frames[-1]
            k = _is_kernel_frame(leaf)
            if k:
                frames_kernel += n
            else:
                frames_user += n
            name = _frame_name(leaf)
            row = leaves.setdefault(name, [0, 0, 0])
            row[0] += n
            row[2] += n
            if k:
                row[1] += n
    rows = sorted(((name, c, k, total)
                   for name, (c, k, tot) in leaves.items()),
                  key=lambda r: (-r[1], r[0]))
    return {"total": total, "unresolved": unresolved, "fault": fault,
            "frames_user": frames_user, "frames_kernel": frames_kernel,
            "total_frames": total_frames, "unknown_frames": unknown_frames,
            "rows": rows[:TOP_SYMBOLS], "n_symbols": len(leaves)}


def sum_folded(out_path, input_paths):
    """Deterministic summation of folded-stack files (the workflow's
    canonical aggregate step): dict stack -> summed count,
    written sorted by stack string. Raises SystemExit on a malformed line."""
    sums = {}
    for path in input_paths:
        with open(path, "r", encoding="utf8", errors="replace") as f:
            for i, line in enumerate(f):
                if not line.strip():
                    continue
                m = _FOLDED_RE.match(line.rstrip("\n"))
                if not m or not int(m.group(2)) >= 0:
                    raise SystemExit(
                        f"{path}:{i + 1}: not a folded stack line: {line!r}")
                sums[m.group(1)] = sums.get(m.group(1), 0) + int(m.group(2))
    with open(out_path, "w", encoding="utf8", newline="") as f:
        for stack in sorted(sums):
            f.write(f"{stack} {sums[stack]}\n")
    return len(sums)


# perf script frame line: `<hex-addr> <symbol>+<off> (<DSO>)` — the DSO
# column is the GROUND TRUTH for kernel classification
# ([kernel.kallsyms] etc.); an unresolved address has a `0x...`
# pseudo-symbol. The whole `sym+off` token is kept verbatim as the folded
# frame name.
# the symbol may contain spaces (`<fn(), ()>`): it is everything up to the LAST parenthesis-free (DSO) group
_PS_FRAME_RE = re.compile(r"^\s+[0-9a-fA-F]+\s+(.+)\s+\(([^()]+)\)\s*$")
_PS_KERNEL_DSO = ("[kernel.kallsyms]",)
# perf script SAMPLE HEADER: `comm pid[/tid] [tid] [cpu] timestamp: event:`
# (real perf prints `pid tid` or the older `tid/tgid`; the optional `[cpu]`
# group is tolerated) — timestamp, then the EVENT name with its own
# trailing colon (e.g. `cpu-clock:`). Without a header match, a non-frame
# line simply ends the previous stack.
_PS_HEADER_RE = re.compile(
    r"^\S+\s+\d+(/\d+)?(\s+\d+)?\s+(\[\d+\]\s+)?[0-9]+(?:\.[0-9]+)?:\s+\S+.*:")


def _ps_is_kernel_dso(dso):
    d = dso.strip()
    return d in _PS_KERNEL_DSO or d.startswith("[kernel.")


def collapse_perf_script(text):
    """Cargo-free collapse of ONE saved `perf script` output (the archived
    per-run GROUND TRUTH, read WITH its DSO column) into folded-stack
    lines with kernel attribution:
      - a frame whose DSO is `[kernel.kallsyms]` (or any `[kernel.…]`) is
        mapped into the folded stack with the `_[k]` marker appended —
        this marker comes from OUR parser, not from an assumed inferno
        kernel annotation option;
      - a kernel frame whose symbol is an unresolved `0x…` address counts
        as a kernel sample with NO kallsyms symbol (kptr missing) and
        leaves a `[unknown]_[k]` frame;
      - every sample (header line) contributes count 1 to its stack.
    Returns (folded_lines_sorted, stats) with stats carrying samples,
    kernel_frames, kernel_unresolved and a kptr_missing reason."""
    sums = {}
    stats = {"samples": 0, "kernel_frames": 0, "kernel_unresolved": 0}
    stack = []

    def flush():
        if stack:
            # perf script prints the callchain LEAF FIRST; the folded format is ROOT FIRST (leaf last)
            key = ";".join(reversed(stack))
            sums[key] = sums.get(key, 0) + 1
            stack.clear()
    for raw in text.splitlines():
        line = raw.rstrip()
        m = _PS_FRAME_RE.match(line)
        if m:
            sym, dso = m.group(1), m.group(2)
            if _ps_is_kernel_dso(dso):
                stats["kernel_frames"] += 1
                if sym.startswith("0x"):
                    stats["kernel_unresolved"] += 1
                    frame = "[unknown]_[k]"
                else:
                    frame = sym + "_[k]"
            else:
                frame = "[unknown]" if sym.startswith("0x") else sym
            stack.append(frame)
            continue
        # a new sample header (or blank/other line) ends the previous stack
        if stack:
            flush()
        if _PS_HEADER_RE.match(line):
            stats["samples"] += 1
    flush()
    lines = [f"{stack} {sums[stack]}" for stack in sorted(sums)]
    stats["kptr_missing"] = \
        (f"{stats['kernel_frames'] - stats['kernel_unresolved']} kernel "
         f"frames resolved; {stats['kernel_unresolved']} kernel samples "
         "have no kallsyms symbol (kptr_restrict or missing symbols) — "
         "kernel attribution UNREADABLE for those samples"
         if stats["kernel_unresolved"] else None)
    return lines, stats


def collapse_script(out_path, input_paths):
    """Aggregate one or more saved `perf script` files into one folded file
    (per-run fold step of the workflow). Returns the aggregate stats."""
    totals = {"samples": 0, "kernel_frames": 0, "kernel_unresolved": 0}
    sums = {}
    for path in input_paths:
        with open(path, "r", encoding="utf8", errors="replace") as f:
            lines, st = collapse_perf_script(f.read())
        for k in ("samples", "kernel_frames", "kernel_unresolved"):
            totals[k] += st[k]
        for line in lines:
            m = _FOLDED_RE.match(line)
            sums[m.group(1)] = sums.get(m.group(1), 0) + int(m.group(2))
    with open(out_path, "w", encoding="utf8", newline="") as f:
        for stack in sorted(sums):
            f.write(f"{stack} {sums[stack]}\n")
    print(f"p320 --collapse-script: wrote {out_path} "
          f"({len(sums)} stacks, {totals['samples']} samples, "
          f"{totals['kernel_frames']} kernel frames, "
          f"{totals['kernel_unresolved']} kernel-unresolved"
          f"{' — KPTR MISSING' if totals['kernel_unresolved'] else ''})")
    return totals


def folded_stats(folded_dir):
    """Per scenario x arm folded tables, or None when the dir is omitted."""
    if folded_dir is None:
        return None
    out = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            path = os.path.join(folded_dir, f"{scenario}-{arm}.folded.txt")
            out[f"{scenario}/{arm}"] = parse_folded(path) \
                if os.path.isfile(path) else None
    return out


def parse_perf_report(path):
    """Parse a saved `perf report --stdio --no-children --sort dso,symbol
    --percent-limit 0 -g none` table into [(pct, dso, symbol), ...]."""
    rows = []
    with open(path, "r", encoding="utf8", errors="replace") as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith(("#", ".")):
                continue
            m = REPORT_ROW_RE.match(line)
            if m:
                rows.append((float(m.group(1)), m.group(2), m.group(3)))
    return rows


def report_tables(reports_dir):
    if reports_dir is None:
        return None
    out = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            path = os.path.join(reports_dir, f"{scenario}-{arm}.report.txt")
            out[f"{scenario}/{arm}"] = parse_perf_report(path) \
                if os.path.isfile(path) else None
    return out


# ── saved annotate / objdump / Callgrind top-8 artifacts (consumed, not linked)
def _open_maybe_gz(path):
    opener = gzip.open if path.endswith(".gz") else open
    return opener(path, "rt", encoding="utf8", errors="replace")


def parse_cg_artifact(path):
    """Parse one p320_cg_extract.py per-function annotation artifact: the
    header lines `fn <name>`, `file <path>`, `self_ir <total>` and
    `events <names...>`, then one `insn <positions...> <events...>` record
    per position (the artifact is sorted by self-Ir-per-position
    descending, so the FIRST insn record is the hottest position). The
    exact SELF Ir total and the exact per-position event counts come from
    the RAW callgrind.out — there is NO file-scoped callgrind_annotate
    interpretation any more."""
    fn = file = None
    self_ir = None
    events = []
    insns = []
    with _open_maybe_gz(path) as f:
        for line in f:
            t = line.split()
            if not t:
                continue
            if t[0] == "fn" and len(t) >= 2:
                fn = " ".join(t[1:])
            elif t[0] == "file" and len(t) >= 2:
                file = " ".join(t[1:])
            elif t[0] == "self_ir" and len(t) == 2:
                self_ir = int(t[1])
            elif t[0] == "events":
                events = t[1:]
            elif t[0] == "insn" and len(t) >= 2:
                nevents = max(1, len(events))
                insns.append((tuple(t[1:-nevents]),
                              [int(v) for v in t[-nevents:]]))
    return {"kind": "cg", "fn": fn, "file": file, "self_ir": self_ir,
            "events": events, "n_positions": len(insns),
            "top_pos": insns[0][0] if insns else None,
            "top_pos_ir": insns[0][1][0] if insns else None}


def parse_annotate_artifact(path):
    """Parse a saved `perf annotate --stdio` text: per-instruction overhead
    percents (colon or address separated); top instruction ratio = max."""
    pcts = []
    with _open_maybe_gz(path) as f:
        for line in f:
            m = ANNO_PCT_RE.match(line)
            if m:
                pcts.append(float(m.group(1)))
    return {"kind": "annotate", "n_instr": len(pcts),
            "top_pct": max(pcts) if pcts else None}


def parse_objdump_artifact(path):
    """Parse a saved `objdump -d -C` text: first symbol header + instruction
    line count."""
    sym = None
    n = 0
    with _open_maybe_gz(path) as f:
        for line in f:
            m = OBJDUMP_SYM_RE.match(line.rstrip("\n"))
            if m and sym is None:
                sym = m.group(2)
            elif OBJDUMP_INSN_RE.match(line):
                n += 1
    return {"kind": "objdump", "symbol": sym, "n_insn": n}


_EVIDENCE_PARSERS = {"annotate": parse_annotate_artifact,
                     "objdump": parse_objdump_artifact,
                     "cg": parse_cg_artifact}


def _scan_evidence_cell(dirpath, cell, kind):
    """Resolve one cell's top-8 artifact slots from the directory listing
    (works regardless of the munged-symbol middle component): a slot is
    PRESENT when its gzipped excerpt exists and parses; MISSING when only a
    `.not-annotated.txt` / `.not-found.txt` marker exists (reason quoted) or
    when nothing at all was saved for that slot index."""
    ann_suffix = (re.escape("annotation.txt.gz") if kind == "cg"
                  else re.escape("txt.gz"))
    gz_re = re.compile(
        rf"^{re.escape(cell if kind != 'cg' else 'cg_' + cell)}\.([1-8])\..+"
        rf"{ann_suffix}\Z")
    miss_re = re.compile(
        rf"^{re.escape(cell if kind != 'cg' else 'cg_' + cell)}\.([1-8])\..+"
        r"\.(not-annotated|not-found)\.txt\Z")
    found, missing = {}, {}
    if os.path.isdir(dirpath):
        for name in sorted(os.listdir(dirpath)):
            m = gz_re.fullmatch(name)
            if m:
                slot = int(m.group(1))
                try:
                    parsed = _EVIDENCE_PARSERS[kind](
                        os.path.join(dirpath, name))
                except (OSError, EOFError, gzip.BadGzipFile) as e:
                    found[slot] = {"kind": kind, "parse_error": str(e)}
                else:
                    found[slot] = parsed
                continue
            m = miss_re.fullmatch(name)
            if m:
                with open(os.path.join(dirpath, name), "r",
                          encoding="utf8", errors="replace") as f:
                    missing[int(m.group(1))] = f.readline().strip()
    slots = []
    for i in range(1, TOP8 + 1):
        if i in found:
            slots.append({"i": i, "present": True, "data": found[i],
                          "reason": None})
        else:
            reason = missing.get(i) \
                or "(no artifact saved for this slot index)"
            slots.append({"i": i, "present": False, "data": None,
                          "reason": reason})
    return slots


def evidence_tables(annotate_dir, objdump_dir, cg_dir):
    """Per-cell top-8 slot tables for each evidence kind, or None when the
    directory is omitted."""
    out = {}
    for kind, dirpath in (("annotate", annotate_dir),
                          ("objdump", objdump_dir),
                          ("cg", cg_dir)):
        if dirpath is None:
            out[kind] = None
            continue
        cells = {}
        for scenario in SCENARIOS:
            for arm in ARMS:
                cells[f"{scenario}/{arm}"] = \
                    _scan_evidence_cell(dirpath, f"{scenario}-{arm}", kind)
        out[kind] = cells
    return out


# ── statistics ───────────────────────────────────────────────────────────────
def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return None
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def reduce_campaign(recs):
    stats = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            rs = [r for r in recs
                  if r["scenario"] == scenario and r["arm"] == arm]
            assert len(rs) == REPS, \
                f"{scenario}/{arm}: expected {REPS} runs, got {len(rs)}"
            stats[f"{scenario}/{arm}"] = {
                "n": len(rs),
                "median_ns_per_op": _median([r["data"]["ns_per_op"] for r in rs]),
                "median_ops": _median([r["data"]["ops"] for r in rs]),
                "median_maxrss_kb": _median([r["rusage"]["maxrss_kb"] for r in rs]),
                "median_minflt": _median([r["rusage"]["minflt"] for r in rs]),
                "median_majflt": _median([r["rusage"]["majflt"] for r in rs]),
            }
    for scenario in SCENARIOS:
        by_rep = {}
        for r in recs:
            if r["scenario"] == scenario:
                by_rep.setdefault(r["rep"], {})[r["arm"]] = r["data"]["ns_per_op"]
        logs = [math.log(v["sefer"] / v["mi"])
                for _, v in sorted(by_rep.items()) if len(v) == 2]
        n = len(logs)
        gm = math.exp(sum(logs) / n) if n else None
        ci = None
        if n >= 2:
            mean = sum(logs) / n
            sd = math.sqrt(sum((x - mean) ** 2 for x in logs) / (n - 1))
            half = T95_BY_DF[n - 1] * sd / math.sqrt(n)
            ci = (math.exp(mean - half), math.exp(mean + half), n, n - 1,
                  T95_BY_DF[n - 1])
        stats[f"{scenario}/ratio"] = {"gm": gm, "ci": ci}
    return stats


# ── report + CSV builders (deterministic) ────────────────────────────────────
def _fmt(v, spec=".3f"):
    return "—" if v is None else format(v, spec)


def _pct(v):
    return "—" if v is None else f"{v:.2%}"


def reduce_inputs(timed_path, profile_path, folded_dir, reports_dir,
                  annotate_dir=None, objdump_dir=None, cg_dir=None):
    id_ = parse_identity(os.path.join(
        os.path.dirname(os.path.abspath(timed_path)), "machine.txt"))
    timed = validate_records(parse_jsonl(timed_path), id_, profiled=False)
    bad = pair_checksum_check(timed)
    assert not bad, "timed campaign pair checksum failures:\n  " \
        + "\n  ".join(bad)
    profile = None
    if profile_path is not None:
        profile = validate_records(parse_jsonl(profile_path), id_, profiled=True)
        bad = pair_checksum_check(profile)
        assert not bad, "profiled campaign pair checksum failures:\n  " \
            + "\n  ".join(bad)
    return id_, timed, profile, folded_stats(folded_dir), \
        report_tables(reports_dir), \
        evidence_tables(annotate_dir, objdump_dir, cg_dir)


def _evidence_cell_lines(md, ev_cell, label, fmt):
    """Data-only lines for one cell's top-8 evidence slots."""
    if ev_cell is None:
        md.append(f"- {label}: directory not supplied (artifacts left as "
                  "files only, not parsed).")
        return
    present = [s for s in ev_cell if s["present"]]
    missed = [s for s in ev_cell if not s["present"]]
    md.append(f"- {label}: {len(present)}/{TOP8} present, "
              f"{len(missed)} missing.")
    for s in present:
        md.append(f"  - slot {s['i']}: {fmt(s['data'])}")
    for s in missed:
        md.append(f"  - slot {s['i']}: missing ({s['reason']})")


def _cell_profile_section(md, key, folded, reports, evidence):
    f = folded[key] if folded else None
    r = reports[key] if reports else None
    md.append(f"#### {key}")
    if f is None:
        md.append("- no aggregated folded stack for this cell (sampling "
                  "unavailable or artifact missing).")
    else:
        if f["total"] == 0:
            md.append(f"- folded file present but EMPTY ({f['total']} "
                      "samples).")
            return
        frame_share = f["unknown_frames"] / f["total_frames"] \
            if f["total_frames"] else 0.0
        leaf_share = f["unresolved"] / f["total"]
        warn = (f" **WARNING: unknown frame occurrences above "
                f"{UNRESOLVED_WARN:.0%} (frame share)**"
                if frame_share > UNRESOLVED_WARN else "")
        md.append(f"- {f['total']} samples over {f['n_symbols']} leaf "
                  f"symbols; unknown FRAME OCCURRENCES {f['unknown_frames']} "
                  f"of {f['total_frames']} frames ({frame_share:.2%} frame "
                  f"share){warn}; unknown-LEAF samples {f['unresolved']} of "
                  f"{f['total']} samples ({leaf_share:.2%} leaf-sample "
                  "share) — the two fractions are reported SEPARATELY; "
                  "leaf-position share: user "
                  f"{_pct(f['frames_user'] / f['total'])}, kernel "
                  f"{_pct(f['frames_kernel'] / f['total'])}; samples whose "
                  f"stack crosses the page-fault path: {f['fault']} "
                  f"({_pct(f['fault'] / f['total'])}).")
        md.append("")
        md.append("| # | symbol (leaf) | self samples | % all | % user (of "
                  "user leaf samples) | % kernel (of kernel leaf samples) |")
        md.append("|---:|---|---:|---:|---:|---:|")
        uden, kden = f["frames_user"], f["frames_kernel"]
        for i, (name, count, kcount, tot) in enumerate(f["rows"], 1):
            md.append(f"| {i} | `{name}` | {count} | {count / tot:.2%} | "
                      f"{(count - kcount) / uden if uden else 0:.2%} | "
                      f"{kcount / kden if kden else 0:.2%} |")
    if r is None:
        md.append("- no saved perf report table parsed for this cell.")
    else:
        md.append("")
        md.append(f"Parsed `perf report` top rows ({len(r)} rows parsed, "
                  "dso/symbol as reported):")
        for pct, dso, sym in r[:10]:
            md.append(f"- {pct:.2f}% `{dso}` `{sym}`")
    if evidence is not None:
        ann, obj, cg = (evidence["annotate"][key] if evidence["annotate"]
                        else None,
                        evidence["objdump"][key] if evidence["objdump"]
                        else None,
                        evidence["cg"][key] if evidence["cg"] else None)
        _evidence_cell_lines(md, ann, "perf annotate top-8 (fp build, "
                             "representative rep-15 perf.data)",
                             lambda d: d.get("parse_error")
                             or (f"{d['n_instr']} instruction lines, top "
                                 f"instruction {_fmt(d['top_pct'])} %"
                                 if d["kind"] == "annotate" else "?"))
        _evidence_cell_lines(md, obj, "objdump top-8 (plain no-FP build)",
                             lambda d: d.get("parse_error")
                             or (f"symbol `{d['symbol']}`, {d['n_insn']} "
                                 "instructions disassembled"))
        _evidence_cell_lines(md, cg, "Callgrind top-8 self-Ir annotations "
                             "(plain build, scale 0.25; raw callgrind.out "
                             "via p320_cg_extract — exact per-function self "
                             "Ir and per-position cost, NOT file-scoped)",
                             lambda d: d.get("parse_error")
                             or (f"fn `{d['fn']}` in `{d['file']}`: self Ir "
                                 f"{d['self_ir']}, {d['n_positions']} "
                                 f"positions, hottest position Ir "
                                 f"{d['top_pos_ir']} at {d['top_pos']}"))
    md.append("")


def build_report(timed_path, profile_path=None, folded_dir=None,
                 reports_dir=None, annotate_dir=None, objdump_dir=None,
                 cg_dir=None):
    id_, timed, profile, folded, reports, evidence = reduce_inputs(
        timed_path, profile_path, folded_dir, reports_dir, annotate_dir,
        objdump_dir, cg_dir)
    tstats = reduce_campaign(timed)
    pstats = reduce_campaign(profile) if profile is not None else None
    md = [
        "# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback", "",
        "Derived only from the raw JSONL files and machine.txt plus the",
        "supplied folded / perf-report artifacts (parsed here, not merely",
        "linked). One child judge process per launch; the TIMED campaign is",
        "the PLAIN build (no frame pointers), sha256",
        f"`{id_['plain_binary_sha256']}`; the PROFILED campaign is the FP",
        "build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),",
        f"sha256 `{id_['fp_binary_sha256']}`, EVERY launch wrapped as",
        "`perf record -F 1999 -e cpu-clock --call-graph fp` with its own",
        "perf.data (16 per scenario x arm, then collapsed and SUMMED into",
        "one folded file per cell before rendering).",
        "", f"HEAD `{id_['git_head']}`, {id_['rustc']}, CPU: {id_['cpu']}",
        f"(host class: {id_['host'] or 'undetermined'}, matched",
        "case-insensitively), OS: " + id_["os"] + ".",
        "THP enabled (raw): " + id_["thp_mode_raw"] + " (active token "
        f"`{id_['thp_mode']}` by the shared rule docs/perf/p318/thp_mode.py,",
        "inlined in this reducer).",
        "",
        f"Schedule (both campaigns): {REPS} reps x {len(SCENARIOS)} scenarios",
        "x 2 paired arms = 192 records; scenario manifest order (grow64,",
        "growmix, regrow, wild, phase, control grow1k) rotated by (rep-1)%6;",
        "ABBA/BAAB arm order (odd reps sefer first, even reps mi first);",
        "seed=1 scale=1; per-(rep, scenario) pair checksum equality enforced",
        "in both campaigns.", "",
        "TIMED campaign (plain build, bare judge — clean times, no profiler):",
        "", "| scenario | arm | n | median ns/op | median ops | median maxrss KiB |"
           " median minflt | median majflt |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in SCENARIOS:
        for arm in ARMS:
            s = tstats[f"{scenario}/{arm}"]
            md.append(f"| {scenario} | {arm} | {s['n']} | "
                      f"{_fmt(s['median_ns_per_op'])} | {_fmt(s['median_ops'], 'g')} | "
                      f"{_fmt(s['median_maxrss_kb'], '.1f')} | "
                      f"{_fmt(s['median_minflt'], 'g')} | "
                      f"{_fmt(s['median_majflt'], 'g')} |")
    md += ["", "Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,",
           "geometric mean with a 95% two-sided Student-t interval (df 15):",
           "", "| scenario | gm ratio [95% CI] |", "|---|---|"]
    for scenario in SCENARIOS:
        r = tstats[f"{scenario}/ratio"]
        ci = r["ci"]
        txt = "—" if r["gm"] is None else (
            f"{r['gm']:.4f} [{ci[0]:.4f}; {ci[1]:.4f}] "
            f"(n={ci[2]}, df={ci[3]}, t={ci[4]:.3f})")
        ctrl = " (control)" if scenario == CONTROL else ""
        md.append(f"| {scenario}{ctrl} | {txt} |")
    if profile is None:
        md += ["", "**PROFILE UNAVAILABLE**: no profiled campaign was "
                   "supplied (`--profile` omitted) — or cpu-clock sampling "
                   "was unavailable on the host (see below). No flamegraphs, "
                   "self tables or annotate artifacts exist for this run; "
                   "only the timed table above and the Callgrind artifacts "
                   "describe the profile."]
    else:
        md += ["", "PROFILED campaign (FP build under cpu-clock sampling —",
               "these times INCLUDE the profiler overhead and are NOT",
               "comparable with the TIMED table; they exist so every one of",
               "the 16 per-cell launches carries its own perf.data whose",
               "stacks are folded into the per-cell tables below):",
               "", "| scenario | arm | median ns/op UNDER SAMPLING |",
               "|---|---|---:|"]
        for scenario in SCENARIOS:
            for arm in ARMS:
                s = pstats[f"{scenario}/{arm}"]
                md.append(f"| {scenario} | {arm} | "
                          f"{_fmt(s['median_ns_per_op'])} |")
    md += ["", "Sampling:", ""]
    if id_["sampling"] == "yes":
        md.append("- available: the workflow verified software cpu-clock "
                  "recording (`perf list sw` and `perf stat -e cpu-clock` "
                  "outputs are advisory evidence; the probe record is "
                  "DEFINITIVE, and a failed sysctl counts as perf "
                  "unavailable) with `perf_event_paranoid=-1` / "
                  "`kptr_restrict=0` applied and saved) before profiling; "
                  "flamegraphs and normalized diff graphs come from the "
                  "installed Inferno commands (collapse-perf / fold / "
                  "diff-folded / flamegraph), Callgrind ran on the PLAIN "
                  "no-FP build with `--dump-instr=yes --cache-sim=yes "
                  "--LL=33554432,16,64` at scale 0.25.")
    else:
        md += [
            f"- NOT available: {id_['fallback']}",
            "- PROFILE UNAVAILABLE for cpu-clock sampling: no perf.data, no",
            "  folded stacks, no flamegraphs; the Callgrind arm (plain build,",
            "  scale 0.25, instruction + cache simulation) is the fallback",
            "  profiler and ran unconditionally, so per-symbol Ir / Dr / Dw /",
            "  D1mr / D1mw / DLmr / DLmw annotations still exist.",
        ]
    md += ["", "Per-cell profiles (folded = aggregate of that cell's 16",
           "launches; symbol self time = leaf-frame count):", ""]
    for scenario in SCENARIOS:
        ctrl = " (control)" if scenario == CONTROL else ""
        md.append(f"### {scenario}{ctrl}")
        for arm in ARMS:
            _cell_profile_section(md, f"{scenario}/{arm}", folded, reports,
                                  evidence)
    md += [
        "This slot is measurement-only: there is NO preregistered decision",
        "rule and the ratios above are descriptive. The optimization-lever",
        "decision protocol still applies to any lever extracted from the",
        "profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the",
        "flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the",
        "second-pass analysis plan and the limitations of hosted-runner",
        "software sampling are documented in",
        "docs/research/320_profiling_plan.md.",
    ]
    return "\n".join(md) + "\n"


CSV_HEADER = ("campaign", "scenario", "arm", "n", "median_ns_per_op",
              "median_ops", "median_maxrss_kib", "median_minflt",
              "median_majflt", "gm_ratio_sefer_over_mi", "ci_lo", "ci_hi",
              "profile_cell", "folded_samples", "folded_unresolved",
              "folded_unresolved_frac", "folded_unknown_frames",
              "folded_unknown_frames_frac", "folded_frames_user_frac",
              "folded_frames_kernel_frac", "folded_fault_frac",
              "folded_top_symbol", "folded_top_symbol_self_samples")
# One STABLE rectangular header: every row carries ALL 23 columns; the
# folded-profile cells are empty ("") on timed/profiled median rows and the
# timing/ratio cells are empty on folded per-cell rows.


def _csv_rows(campaign, stats):
    rows = []
    for scenario in SCENARIOS:
        r = stats[f"{scenario}/ratio"]
        ci = r["ci"] or (None, None)
        for arm in ARMS:
            s = stats[f"{scenario}/{arm}"]
            rows.append([campaign, scenario, arm, s["n"],
                         format(s["median_ns_per_op"], ".6f"),
                         s["median_ops"],
                         format(s["median_maxrss_kb"], ".1f"),
                         s["median_minflt"], s["median_majflt"],
                         "" if r["gm"] is None else format(r["gm"], ".6f"),
                         "" if ci[0] is None else format(ci[0], ".6f"),
                         "" if ci[1] is None else format(ci[1], ".6f")]
                        + [""] * 11)
    return rows


def build_csv(timed_path, profile_path=None, folded_dir=None,
              reports_dir=None, annotate_dir=None, objdump_dir=None,
              cg_dir=None):
    _id_, timed, profile, folded, reports, _ev = reduce_inputs(
        timed_path, profile_path, folded_dir, reports_dir, annotate_dir,
        objdump_dir, cg_dir)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for row in _csv_rows("timed", reduce_campaign(timed)):
        w.writerow(row)
    if profile is not None:
        for row in _csv_rows("profiled_cpu_clock", reduce_campaign(profile)):
            w.writerow(row)
    if folded is not None:
        for scenario in SCENARIOS:
            for arm in ARMS:
                f = folded[f"{scenario}/{arm}"]
                cell = [f"{scenario}/{arm}"] + [""] * 10
                if f is not None and f["total"] != 0:
                    top = f["rows"][0] if f["rows"] else ("", 0, 0, f["total"])
                    cell[1:] = [f["total"], f["unresolved"],
                                format(f["unresolved"] / f["total"], ".6f"),
                                f["unknown_frames"],
                                format(f["unknown_frames"] / f["total_frames"],
                                       ".6f") if f["total_frames"] else "",
                                format(f["frames_user"] / f["total"], ".6f"),
                                format(f["frames_kernel"] / f["total"], ".6f"),
                                format(f["fault"] / f["total"], ".6f"),
                                top[0], top[1]]
                w.writerow([""] * 12 + cell)
    return buf.getvalue()


# ── --check (byte-compare, never overwrite) ──────────────────────────────────
def check(timed_path, profile_path, folded_dir, reports_dir, report_path,
          csv_path=None, annotate_dir=None, objdump_dir=None, cg_dir=None):
    try:
        md = build_report(timed_path, profile_path, folded_dir, reports_dir,
                          annotate_dir, objdump_dir, cg_dir)
        with open(report_path, "r", encoding="utf8", newline="") as f:
            if f.read() != md:
                return False
        if csv_path is not None:
            body = build_csv(timed_path, profile_path, folded_dir,
                             reports_dir, annotate_dir, objdump_dir, cg_dir)
            with open(csv_path, "r", encoding="utf8", newline="") as f:
                if f.read() != body:
                    return False
        return True
    except (AssertionError, SystemExit):
        return False


# ── --selftest (fixtures use the DRIVER's record constructor) ────────────────
# The judge's ACTUAL stdout shape (mandatory base keys PLUS the
# unconditional extras of enabled.rs lines 814-836/980 PLUS cfg-gated
# extras) — the selftest positive fixture carries ALL of these so the
# nine-key toy fixture is gone for good.
FIXTURE_JUDGE_EXTRAS = {
    "pool_req": 4, "pool_res": 4,
    # New-format THP fields (enabled.rs line 698): applies=false and
    # req/res JSON null on ALL P320 records (sefer/mi arms only).
    "thp_req": None, "thp_res": None, "thp_hinted": 0,
    "thp_req_applies": False,
    "anon_huge_peak": 0, "anon_huge_end": 0,
    "user_ms": 1.5, "kernel_ms": 0.25, "faults": 100,
    "lane_second_chance": 7,       # cfg-gated extra: allowed, preserved
    "wall_ns": 12345678,           # cfg-gated extra (WJ_PROF)
}
# Repo-root source of truth for the reusable full-source fixture validation:
# the judge entry module PLUS every producer module it pulls in with
# `#[path = "file.rs"]` (currently thp_request.rs, which emits pool_req,
# pool_res, thp_req, thp_res, thp_hinted and thp_req_applies — keys that
# enabled.rs itself does NOT emit), discovered transitively so the module
# set is derived from the source, never hand-listed.
JUDGE_SOURCE_DIR_REL = os.path.join("..", "..", "..", "examples",
                                    "g1_wild_judge")
JUDGE_SOURCE_ENTRY = "enabled.rs"
_PATH_MOD_RE = re.compile(r'#\[path\s*=\s*"([^"]+)"\]')
_JUDGE_SRC_KEY_RE = re.compile(r'\\"([A-Za-z0-9_]+)\\":')


def judge_source_keys(src_dir=None):
    """Reusable full-source fixture validation: read the ACTUAL emit of the
    judge producer sources — examples/g1_wild_judge/enabled.rs (entry;
    format-string lines ~814-836 and the final println!) PLUS every module
    included via `#[path = "file.rs"] mod ...;`, transitively (currently
    thp_request.rs). Return every `\"key\":` any of them can emit. The
    selftest asserts the mandatory subset and every fixture key appear in
    the union, so the fixture can never drift away from the judge's stdout
    contract — and deleting a mandatory key from EITHER producer file turns
    the selftest red."""
    if src_dir is None:
        src_dir = os.path.normpath(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), JUDGE_SOURCE_DIR_REL))
    texts = {}
    queue = [JUDGE_SOURCE_ENTRY]
    while queue:
        name = queue.pop()
        if name in texts:
            continue
        with open(os.path.join(src_dir, name), "r", encoding="utf8") as f:
            text = f.read()
        texts[name] = text
        queue.extend(_PATH_MOD_RE.findall(text))
    keys = set()
    for text in texts.values():
        keys.update(_JUDGE_SRC_KEY_RE.findall(text))
    return keys


def _fixture_machine(sampling="yes"):
    return (
        "git HEAD: " + "0" * 40 + "\n"
        "rustc: rustc 1.90.0 (selftest)\n"
        "cpu: AMD Ryzen 9 7950X (32 logical cores)\n"
        "os: Linux selftest\n"
        "THP enabled: always [madvise] never\n"
        "THP defrag: always [defer] never\n"
        "plain binary sha256: " + "a" * 64 + "\n"
        "fp binary sha256: " + "b" * 64 + "\n"
        "inferno-collapse-perf: inferno 0.11.7\n"
        "inferno-diff-folded: inferno 0.11.7\n"
        "inferno-flamegraph: inferno 0.11.7\n"
        "sampling: " + sampling + "\n")


def _fixture_records(profiled, sha, bin_base):
    """192 synthetic records per campaign built by
    p320_driver.build_record (the ONE shared constructor used for real
    launches), for ONE campaign. `bin_base` must be the ABSOLUTE judge
    path (only its basename is recorded; the perf_argv tail carries the
    absolute path, exactly like the driver's run())."""
    ru = types.SimpleNamespace(ru_utime=0.001, ru_stime=0.001, ru_minflt=60,
                               ru_majflt=0, ru_maxrss=4096)
    recs = []
    for rep in range(1, REPS + 1):
        order = p320_driver.scenario_order(rep)
        for scenario in order:
            arms = p320_driver.pair_order(scenario, rep)
            ck = 1000 + rep * 10 + SCENARIOS.index(scenario)
            for pos, arm in enumerate(arms):
                data = {
                    "scenario": scenario, "arm": arm,
                    "seed": p320_driver.SEED, "scale": p320_driver.SCALE,
                    "ops": 100000,
                    "ns_per_op": (14.0 if profiled else 10.0)
                    + (arm == "mi") * -2.0,
                    "peak_rss": 1 << 20, "end_rss": 1 << 18, "checksum": ck,
                }
                data.update(FIXTURE_JUDGE_EXTRAS)
                judge_argv = [bin_base, scenario, arm, "1", "1"]
                if profiled:
                    name = p320_driver.perf_data_name(scenario, arm, rep)
                    perf_argv = ["perf", "record", "-F", "1999",
                                 "-e", "cpu-clock", "--call-graph", "fp",
                                 "-o", os.path.join("perf/runs", name),
                                 "--"] + judge_argv
                else:
                    name, perf_argv = None, None
                rec = p320_driver.build_record(
                    os.path.basename(bin_base), sha, scenario, arm, rep,
                    pos, order, judge_argv, 0, ru, json.dumps(data), data,
                    profiled=profiled, perf_data=name, perf_argv=perf_argv)
                recs.append(rec)
    return recs


FIXTURE_FOLDED = {
    "grow64-sefer": "main;depot_pop;sefer_alloc 40\n"
                    "sefer_alloc;_raw_spin_lock_[k] 12\n"
                    "main;exc_page_fault_[k];handle_mm_fault_[k] 8\n"
                    "main;free;memcpy 20\n",
    "grow64-mi": "main;bin_slot;mi_malloc 55\n"
                 "main;exc_page_fault_[k];handle_mm_fault_[k] 5\n",
}
# Unknown-accounting fixture: the FRAME-occurrence share and the LEAF-sample
# share MUST come out different here. This is the negative/positive pair
# proving the warning is based on the FRAME share, not the leaf share.
# Numbers: 8 unknown frame occurrences of 62 total frames (~12.9% frame
# share, ABOVE the 10% boundary) but only 2 unknown-LEAF samples of 23
# (~8.7%, BELOW it).
FIXTURE_FOLDED_UNKNOWN = (
    "main;a;b 10\n"          # 10 samples, 30 frames, user leaf `b`
    "main;c 5\n"             # 5 samples, 10 frames, user leaf `c`
    "main;[unknown] 2\n"     # 2 samples, 4 frames, 2 unknown frames, LEAF unknown
    "main;[unknown];d 6\n"   # 6 samples, 18 frames, 6 unknown frames, user leaf
)
# perf-script POSITIVE fixture (actual archived shape: sample header with
# tid [cpu] timestamp: event:, then indented frame records
# `addr sym+off (DSO)`). Kernel classification comes ONLY from the DSO
# column — no Inferno kernel flag is assumed. Second sample has an
# unresolved kernel `0x…` address (kptr_restrict/missing symbols).
FIXTURE_PERF_SCRIPT_POS = (
    "g1_wild_judge 1234 [001] 100.000000: cpu-clock:\n"
    "        ffffffff81001234 _raw_spin_lock+0x1a ([kernel.kallsyms])\n"
    "        7f0e4c00abcd main+0x10 (/opt/bin/fp)\n"
    "g1_wild_judge 1234 [001] 100.001000: cpu-clock:\n"
    "        ffffffff8100abcd 0xffffffffff600000 ([kernel.kallsyms])\n"
    "        7f0e4c1234 memcpy+0x5 (/lib/x86_64-linux-gnu/libc.so.6)\n"
    "g1_wild_judge 1234/1234 [002] 100.002000: cpu-clock:\n"
    "        7f0e4c00aa00 depot_pop+0x40 (/opt/bin/fp)\n")
# perf-script NEGATIVE fixture: the user DSO carries `kernel` in its PATH
# and a frame line lacks the `(DSO)` column entirely (must not be consumed
# as a frame and must not get the `_[k]` marker).
FIXTURE_PERF_SCRIPT_NEG = (
    "g1_wild_judge 1234 [001] 200.000000: cpu-clock:\n"
    "        7f0e4c00abcd main+0x0 (/opt/kernel-ish-tools/fp)\n"
    "        ffffffff81001234 nosym ([kernel.kallsyms])\n"
    "        7f0e4c00ff00 badframe\n")
FIXTURE_REPORT = """# Overhead  Shared Object  Symbol
..........  .............  ....................................
    62.50%  sefer_judge    [.] sefer_alloc::depot_pop
    12.00%  [kernel.kallsyms]  [k] _raw_spin_lock
     6.00%  libc.so.6      [.] memcpy
"""
# Saved top-8 artifacts in the ACTUAL formats the workflow writes (gzipped
# on disk in the selftest; the fixture text below is what gzip receives).
FIXTURE_ANNOTATE = """Percent | Source code & Disassembly of bin/fp
-----------------------------------------------------------
   0.00 :   0: endbr64
  41.67 :   4: push %rbp
  25.00 :   5: mov %rsp,%rbp
"""
FIXTURE_OBJDUMP = """slot/plain:     file format elf64-x86-64

Disassembly of section .text:

0000000000012340 <sefer_alloc::depot_pop>:
   12340: 55 push %rbp
   12341: 48 89 e5 mov %rsp,%rbp
   12344: 31 c0 xor %eax,%eax
"""
# RAW callgrind.out fixture in the ACTUAL Callgrind binary format, fed
# through p320_cg_extract.parse_cg_out + write_annotations exactly like the
# workflow does: fn/fl compressed DEFINITIONS and later bare `fn=(id)` /
# `fl=(id)` REFERENCES, absolute position tokens then `+N` / `-N` / `*`,
# a cfn/cfi/calls call block (whose call-site cost belongs to the CALLER,
# never the callee), an uncompressed literal `cfn=` name, and header
# non-cost lines (`totals:`, `#` comment). Expected SELF Ir totals and
# per-position sums are asserted EXACTLY below; `t` (one-byte name)
# produces an annotation body at or under MIN_BODY_BYTES, so its
# not-annotated marker must exist and be written BEFORE any gzip.
FIXTURE_CG_RAW = (
    "version: 1\n"
    "creator: callgrind-3.22\n"
    "positions: line\n"
    "events: Ir Dr Dw\n"
    "# a raw comment line\n"
    "fn=(1) sefer_alloc::depot_pop\n"
    "fl=(1) /src/depot.rs\n"
    "fn=(2) sefer_alloc::inner\n"
    "fl=(2) /src/inner.rs\n"
    "fn=(1)\n"                       # bare id REFERENCE re-selects depot_pop
    "fl=(1)\n"
    "1 10 2 1\n"                     # absolute position line 1
    "+9 30 5 2\n"                    # +9 -> line 10
    "cfn=(2)\n"                      # compressed callee reference
    "cfi=(2)\n"
    "calls=4 7\n"                    # call block: 4 calls into line 7
    "20 40 8 4\n"                    # call-site cost stays with the CALLER
    "* 5 1 0\n"                      # '*' -> line 20 again (runs the same)
    "-3 6 1 1\n"                     # -3 -> line 17
    "fn=(2)\n"                       # callee's own body
    "fl=(2)\n"                       # its own file again
    "7 100 0 0\n"
    "cfn=sefer_alloc::helper\n"      # UNCOMPRESSED literal callee name
    "cfi=/src/inner.rs\n"
    "calls=2 5\n"
    "5 1 0 0\n"                      # again the caller's (inner's) cost
    "fn=(3) t\n"                     # tiny fn -> short-body gate
    "fl=(1)\n"
    "1 2 0 0\n"
    "totals: 194 18 9\n"             # non-cost header: must be skipped
)


def _write_gz(path, text):
    with gzip.open(path, "wt", encoding="utf8") as f:
        f.write(text)


def selftest():
    import tempfile
    print("p320_reducer selftest: shared THP rule")
    for raw, tok in (("always [madvise] never", "madvise"),
                     ("[always] madvise never", "always"),
                     ("always madvise [never]", "never")):
        assert parse_thp_token(raw) == tok
    for bad in ("always", "always madvise never", "always [weird] never",
                "[madvise] [always]", "", None):
        try:
            parse_thp_token(bad)
            raise SystemExit(f"thp {bad!r} was NOT rejected")
        except ValueError:
            pass
    print("p320_reducer selftest ok: `always [madvise] never` positive, "
          "bare/missing-brackets/unallowed/two-groups rejected")
    assert host_class("AMD Ryzen 9") == "AMD"
    assert host_class("intel(r) Core") == "Intel"
    assert host_class("Apple M1") is None
    print("p320_reducer selftest ok: host class case-insensitive "
          "(AMD/Intel/undetermined)")
    assert host_class("INTEL(R) XEON(R) 6975P-C") == "Intel"
    assert host_class("Intel(R) Xeon(R) 6975P-C") == "Intel"
    assert host_class("AMD EPYC 9V74 80-Core Processor") == "AMD"
    print("p320_reducer selftest ok: host class on real CPU lines "
          "(INTEL(R) XEON(R), Intel(R) Xeon(R) 6975P-C, "
          "AMD EPYC 9V74 80-Core Processor)")

    # ── reusable full-source fixture validation ──────────────────────────
    src_keys = judge_source_keys()
    assert set(p320_driver.JUDGE_BASE_KEYS) <= src_keys, \
        "mandatory judge keys must appear in the real emit source"
    assert set(FIXTURE_JUDGE_EXTRAS) <= src_keys, \
        "fixture extras must appear in the real emit source (enabled.rs " \
        "plus its #[path] producer modules, e.g. thp_request.rs)"
    assert {"scenario", "arm", "seed", "scale", "ops", "ns_per_op",
            "peak_rss", "end_rss", "checksum", "pool_req", "pool_res",
            "thp_req", "thp_res", "thp_hinted", "thp_req_applies",
            "anon_huge_peak", "anon_huge_end", "user_ms", "kernel_ms",
            "faults", "lane_second_chance", "wall_ns"} <= src_keys
    assert "thp_req_applies" in src_keys, \
        "the key-extraction census must see thp_req_applies as emitted " \
        "from the actual source (thp_request.rs)"
    # Negative control: deleting a mandatory key from BOTH producer files
    # (simulated by stripping it from the thp_request.rs AND enabled.rs
    # texts and re-running the same regex pipeline) must leave the
    # mandatory subset unmet — i.e. the selftest would go red.
    def _strip_key(txt, key):
        # Simulated deletion: applied to EVERY producer text. A file that
        # never emitted the key simply stays a no-op contributor.
        out = txt.replace(f'\\"{key}\\":', '\\"_removed\\":')
        assert key not in _JUDGE_SRC_KEY_RE.findall(out), \
            f"key {key} survived the simulated deletion"
        return out
    thp_txt = open(os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), JUDGE_SOURCE_DIR_REL,
        "thp_request.rs")), "r", encoding="utf8").read()
    enabled_txt = open(os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), JUDGE_SOURCE_DIR_REL,
        "enabled.rs")), "r", encoding="utf8").read()
    stripped_keys = set(_JUDGE_SRC_KEY_RE.findall(
        _strip_key(thp_txt, "thp_req_applies"))) | set(
        _JUDGE_SRC_KEY_RE.findall(_strip_key(enabled_txt, "thp_req_applies")))
    assert "thp_req_applies" not in stripped_keys and \
        {"thp_req", "pool_req", "pool_res"} <= stripped_keys, \
        "deleting thp_req_applies from BOTH thp_request.rs and " \
        "enabled.rs must leave the mandatory key subset unmet " \
        "(selftest must be red)"
    print("p320_reducer selftest ok: fixture keys validated against the "
          "actual emit source examples/g1_wild_judge/enabled.rs + "
          "#[path] modules (thp_request.rs); "
          f"{len(src_keys)} emit keys read, incl. thp_req_applies; "
          "simulated deletion from BOTH thp_request.rs and enabled.rs "
          "breaks the subset")

    # ── shared THP cross-field rule on the ACTUAL child record path ────────
    # validate_records (the reducer's child record path) calls
    # p320_driver.validate_judge_data, so the same rule is exercised here.
    thp_rec = {"scenario": "grow64", "arm": "sefer", "seed": 1,
               "scale": 1.0, "ops": 1000, "ns_per_op": 10.0,
               "peak_rss": 8, "end_rss": 4, "checksum": 7}
    thp_new = dict(thp_rec, thp_req=None, thp_res=None,
                   thp_hinted=0, thp_req_applies=False)
    p320_driver.validate_judge_data(thp_new, thp_rec, "selftest-thp-new")
    print("p320_reducer selftest ok: new-format THP record (applies=false, "
          "req/res JSON null) accepted")
    thp_legacy = dict(thp_rec, thp_req=0, thp_res=0, thp_hinted=0)
    p320_driver.validate_judge_data(thp_legacy, thp_rec,
                                    "selftest-thp-legacy")
    print("p320_reducer selftest ok: legacy THP record (flag absent, "
          "numeric req/res incl. zeros) accepted, not a threshold "
          "application")

    def thp_neg(name, data2):
        try:
            p320_driver.validate_judge_data(data2, thp_rec, name)
        except SystemExit as e:
            print(f"p320_reducer selftest ok: {name} rejected "
                  f"({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_reducer selftest: {name} was NOT rejected")

    thp_neg("thp applies=false with numeric req/res",
            dict(thp_new, thp_req=0, thp_res=0))
    thp_neg("thp applies=true on P320 arm",
            dict(thp_new, thp_req_applies=True))
    thp_neg("thp applies=1 (not strict bool)",
            dict(thp_new, thp_req_applies=1))

    # ── FULL positive pipeline: identity + validation + checksums + reduce ──
    d = tempfile.mkdtemp(prefix="p320_selftest_")
    with open(os.path.join(d, "machine.txt"), "w", encoding="utf8") as f:
        f.write(_fixture_machine())
    id_ = parse_identity(os.path.join(d, "machine.txt"))
    timed = _fixture_records(False, "a" * 64, "/opt/judges/g1_wild_judge")
    profile = _fixture_records(True, "b" * 64, "/opt/judges/fp")
    # the DRIVER's own validate_record on every positive fixture record
    # (both campaigns), exactly as the campaign launches are validated
    for r in timed:
        p320_driver.validate_record(r, r["argv"], f"selftest timed {r['rep']}")
    for r in profile:
        p320_driver.validate_record(r, r["argv"],
                                    f"selftest profiled {r['rep']}")
    timed = validate_records(timed, id_, profiled=False)
    profile = validate_records(profile, id_, profiled=True)
    assert not pair_checksum_check(timed) and not pair_checksum_check(profile)
    print("p320_reducer selftest ok: full pipeline identity parsing + "
          "driver validate_record + validate_records + pair checksums on "
          "BOTH fixture campaigns (2 x 192 records, actual-shaped judge "
          "JSON with unconditional + cfg-gated extras)")
    folded_dir = os.path.join(d, "folded")
    os.makedirs(folded_dir)
    for cell, body in FIXTURE_FOLDED.items():
        with open(os.path.join(folded_dir, f"{cell}.folded.txt"), "w",
                  encoding="utf8") as f:
            f.write(body)
    reports_dir = os.path.join(d, "tables")
    os.makedirs(reports_dir)
    for cell in FIXTURE_FOLDED:
        with open(os.path.join(reports_dir, f"{cell}.report.txt"), "w",
                  encoding="utf8") as f:
            f.write(FIXTURE_REPORT)
    # top-8 evidence dirs: annotate + objdump saved formats, gzipped like
    # the workflow; the Callgrind dir is built below from the RAW .out via
    # p320_cg_extract exactly as the workflow does. Slot 1 present
    # (parsed), slot 2 an explicit missing marker, slots 3-8 nothing at
    # all ("(no artifact saved for this slot index)").
    ev_dirs = {}
    for kind, stem, body in (("annotate", "", FIXTURE_ANNOTATE),
                             ("objdump", "", FIXTURE_OBJDUMP)):
        d3 = os.path.join(d, kind)
        os.makedirs(d3)
        ev_dirs[kind] = d3
        _write_gz(os.path.join(d3, f"{stem}grow64-sefer.1.demo.txt.gz"),
                  body)
        with open(os.path.join(d3, f"{stem}grow64-sefer.2.demo."
                               + ("not-annotated.txt" if kind != "objdump"
                                  else "not-found.txt")), "w",
                  encoding="utf8") as f:
            f.write("fixture: symbol inlined/munged, no section\n")
    # ── RAW callgrind.out through p320_cg_extract: exact self-Ir totals, ──
    # ── exact per-position sums, gzip gate BEFORE compression, top-8    ──
    cg_dir = os.path.join(d, "cg")
    os.makedirs(cg_dir)
    ev_dirs["cg"] = cg_dir
    cgout = os.path.join(cg_dir, "callgrind.out")
    with open(cgout, "w", encoding="utf8") as f:
        f.write(FIXTURE_CG_RAW)
    prof = p320_cg_extract.parse_cg_out(FIXTURE_CG_RAW)
    assert prof.positions == ["line"] and prof.events == ["Ir", "Dr", "Dw"], \
        "positions:/events: headers mis-parsed"
    # EXACT self Ir totals: the cost record that follows `calls=` is the INCLUSIVE cost of the call, not the caller's own
    # cost, so it is excluded (depot_pop 10+30+5+6; inner 100); `fn=`/`cfn=`/`calls=` lines are never read as cost records.
    # a callee DEFINED by `cfn=(id) name` must resolve when its own `fn=(id)` block comes later
    late = p320_cg_extract.parse_cg_out(
        "positions: line\nevents: Ir\nfn=(1) caller\ncfn=(2) late_callee\ncalls=3 7\n5 99\n6 4\nfn=(2)\n7 10\n8 20\n")
    assert late.self_ir == {"caller": 4, "late_callee": 30}, f"callee defined by cfn= lost: {late.self_ir}"
    assert prof.self_ir == {"sefer_alloc::depot_pop": 51,
                            "sefer_alloc::inner": 100, "t": 2}, \
        f"self Ir totals wrong: {prof.self_ir}"
    # EXACT per-position instruction sums incl. the '*','+9','-3' deltas.
    assert prof.fn_positions["sefer_alloc::depot_pop"] == \
        {(1,): [10, 2, 1], (10,): [30, 5, 2], (20,): [5, 1, 0],
         (17,): [6, 1, 1]}, \
        f"depot_pop per-position sums wrong: {prof.fn_positions['sefer_alloc::depot_pop']}"
    # the `calls=4 7` target-position token must NEVER be read as a cost
    # record: depot_pop owns NO cost at line 7 (line 7 belongs to inner).
    assert (7,) not in prof.fn_positions["sefer_alloc::depot_pop"], \
        "calls= target position leaked into the caller's cost records"
    assert prof.fn_positions["sefer_alloc::inner"] == \
        {(7,): [100, 0, 0]}, \
        "inner per-position sums wrong"
    picks = p320_cg_extract.write_annotations(
        cgout, cg_dir, "cg_grow64-sefer", prof)
    assert picks == [("sefer_alloc::inner", 100),
                     ("sefer_alloc::depot_pop", 51), ("t", 2)], \
        f"top-8-by-self-Ir order wrong: {picks}"
    assert os.path.isfile(os.path.join(
        cg_dir, "cg_grow64-sefer.1.sefer_alloc__inner.annotation.txt.gz"))
    assert os.path.isfile(os.path.join(
        cg_dir, "cg_grow64-sefer.2.sefer_alloc__depot_pop.annotation.txt.gz"))
    # slot 3: body at/under MIN_BODY_BYTES -> explicit marker, NO gzip
    assert not any(n.startswith("cg_grow64-sefer.3.") and
                   n.endswith(".annotation.txt.gz")
                   for n in os.listdir(cg_dir)), \
        "short-body slot 3 must be gated BEFORE gzip"
    with open(os.path.join(cg_dir, "cg_grow64-sefer.3.t.not-annotated.txt"),
              encoding="utf8") as f:
        r3 = f.read()
    assert "degenerate" in r3 and "63 bytes uncompressed" in r3, \
        f"short-body gate reason missing: {r3!r}"
    for i in range(4, 9):
        with open(os.path.join(cg_dir,
                               f"cg_grow64-sefer.{i}.empty.not-annotated.txt"),
                  encoding="utf8") as f:
            assert "fewer than 8" in f.read()
    ev_tables = evidence_tables(ev_dirs["annotate"], ev_dirs["objdump"],
                                ev_dirs["cg"])
    a1 = ev_tables["annotate"]["grow64/sefer"][0]
    assert a1["present"] and a1["data"]["n_instr"] == 3 \
        and a1["data"]["top_pct"] == 41.67, "annotate fixture parse wrong"
    o1 = ev_tables["objdump"]["grow64/sefer"][0]
    assert o1["present"] and o1["data"]["symbol"] == "sefer_alloc::depot_pop" \
        and o1["data"]["n_insn"] == 3, "objdump fixture parse wrong"
    # the reducer's parse_cg_artifact reads the EXTRACTOR's output format
    c1 = ev_tables["cg"]["grow64/sefer"][0]
    assert c1["present"] and c1["data"]["fn"] == "sefer_alloc::inner" \
        and c1["data"]["file"] == "/src/inner.rs" \
        and c1["data"]["self_ir"] == 100 \
        and c1["data"]["events"] == ["Ir", "Dr", "Dw"] \
        and c1["data"]["n_positions"] == 1 \
        and c1["data"]["top_pos"] == ("7",) \
        and c1["data"]["top_pos_ir"] == 100, "cg artifact parse wrong"
    c2 = ev_tables["cg"]["grow64/sefer"][1]
    assert c2["present"] and c2["data"]["self_ir"] == 51 \
        and c2["data"]["n_positions"] == 4, "cg slot 2 parse wrong"
    slots = ev_tables["cg"]["grow64/sefer"]
    assert len(slots) == TOP8 and sum(s["present"] for s in slots) == 2
    assert not slots[2]["present"] and "degenerate" in slots[2]["reason"]
    assert not slots[3]["present"] and "fewer than 8" in slots[3]["reason"]
    print("p320_reducer selftest ok: RAW callgrind.out via p320_cg_extract — "
          "fn/fl id defs+refs, +N/-N/* position deltas, cfn/cfi/calls call "
          "blocks (explicit pending-call consumption; the inclusive "
          "call cost is not self cost, calls= target never a cost record), exact "
          "self-Ir totals and "
          "per-position sums, top-8-by-self-Ir selection, short-body gate "
          "BEFORE gzip with explicit reason")
    timed_path = os.path.join(d, "raw.jsonl")
    profile_path = os.path.join(d, "profile.jsonl")
    profile_path = os.path.join(d, "profile.jsonl")
    for path, recs in ((timed_path, timed), (profile_path, profile)):
        with open(path, "w", encoding="utf8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in recs))
    md1 = build_report(timed_path, profile_path, folded_dir, reports_dir,
                       ev_dirs["annotate"], ev_dirs["objdump"], ev_dirs["cg"])
    md2 = build_report(timed_path, profile_path, folded_dir, reports_dir,
                       ev_dirs["annotate"], ev_dirs["objdump"], ev_dirs["cg"])
    assert md1 == md2, "report builder is not deterministic"
    csv1 = build_csv(timed_path, profile_path, folded_dir, reports_dir)
    csv2 = build_csv(timed_path, profile_path, folded_dir, reports_dir)
    assert csv1 == csv2, "csv builder is not deterministic"
    crows = list(csv.reader(io.StringIO(csv1)))
    assert len(crows) == 1 + 2 * len(SCENARIOS) * len(ARMS) \
        + len(SCENARIOS) * len(ARMS), \
        f"csv row count {len(crows)} wrong"
    assert all(len(r) == len(CSV_HEADER) for r in crows), \
        "csv rows are not rectangular"
    assert crows[0] == list(CSV_HEADER)
    trow = crows[1]
    assert trow[:3] == ["timed", SCENARIOS[0], ARMS[0]] \
        and all(c == "" for c in trow[12:]), "timed row not padded"
    prow = crows[1 + len(SCENARIOS) * len(ARMS)]
    assert prow[0] == "profiled_cpu_clock" \
        and all(c == "" for c in prow[12:]), "profiled row not padded"
    frow = crows[-1]
    assert frow[12] == f"{SCENARIOS[-1]}/{ARMS[-1]}" \
        and all(c == "" for c in frow[:12]), "folded row not padded"
    grow64_sefer = next(r for r in crows if r[12] == "grow64/sefer")
    assert grow64_sefer[13] == "80" and grow64_sefer[21] == "sefer_alloc" \
        and grow64_sefer[22] == "40", "folded metrics wrong in csv"
    assert grow64_sefer[16] == "0" and grow64_sefer[17] == "0.000000", \
        "unknown-frame columns wrong"

    # ── unknown accounting: frame share vs leaf-sample share + warn ──
    unk_path = os.path.join(d, "unknown.folded.txt")
    with open(unk_path, "w", encoding="utf8") as f:
        f.write(FIXTURE_FOLDED_UNKNOWN)
    u = parse_folded(unk_path)
    frame_frac = u["unknown_frames"] / u["total_frames"]
    leaf_frac = u["unresolved"] / u["total"]
    assert frame_frac != leaf_frac, \
        "control broken: frame fraction equals the leaf-sample fraction"
    assert abs(frame_frac - 8 / 62) < 1e-12 \
        and abs(leaf_frac - 2 / 23) < 1e-12, \
        f"unexpected fractions: frame {frame_frac}, leaf {leaf_frac}"
    assert frame_frac > UNRESOLVED_WARN > leaf_frac, \
        "fixture must straddle the 10% boundary between the two fractions"
    assert frame_unknown_warn(u), "frame share above 10% must warn"
    assert frame_unknown_warn({"unknown_frames": 11, "total_frames": 100}), \
        "11/100 frames must warn"
    assert not frame_unknown_warn({"unknown_frames": 10,
                                   "total_frames": 100}), \
        "exactly 10% frames must NOT warn (strictly-greater boundary)"
    assert not frame_unknown_warn({"unknown_frames": 0,
                                   "total_frames": 100}) \
        and not frame_unknown_warn({"unknown_frames": 0,
                                    "total_frames": 0}), \
        "no unknown frames (or no frames at all) must not warn"
    print("p320_reducer selftest ok: unknown frame occurrences vs "
          "unknown-LEAF samples reported SEPARATELY (fixture frame share "
          f"{frame_frac:.2%} > 10% warns while leaf-sample share "
          f"{leaf_frac:.2%} differs and stays below; 10% exactly does not "
          "warn)")

    # ── kernel DSO accounting from an ACTUAL perf script parser ──
    lines, st = collapse_perf_script(FIXTURE_PERF_SCRIPT_POS)
    assert st["samples"] == 3 and st["kernel_frames"] == 2 \
        and st["kernel_unresolved"] == 1, f"perf script stats wrong: {st}"
    assert st["kptr_missing"], "unresolved kernel symbol must set kptr_missing"
    assert "kptr" in st["kptr_missing"].lower() \
        and "UNREADABLE" in st["kptr_missing"].upper(), \
        "kptr_missing must report kernel attribution UNREADABLE"
    joined = "\n".join(lines)
    assert "_raw_spin_lock+0x1a_[k]" in joined, \
        "kernel DSO frame must carry the appended _[k] marker"
    assert "[unknown]_[k]" in joined, \
        "unresolved kernel address must collapse to [unknown]_[k]"
    assert "main+0x10" in joined and "main+0x10_[k]" not in joined, \
        "user DSO frame must NOT get the kernel marker"
    stacks = dict((l.rsplit(" ", 1)[0], int(l.rsplit(" ", 1)[1]))
                  for l in lines)
    # folded is ROOT FIRST (perf script prints the leaf first): the kernel leaf is the LAST frame
    assert stacks["main+0x10;_raw_spin_lock+0x1a_[k]"] == 1 \
        and stacks["memcpy+0x5;[unknown]_[k]"] == 1 \
        and stacks["depot_pop+0x40"] == 1, f"folded stacks wrong: {lines}"
    # the collapsed output classifies kernel leaves correctly downstream
    col_path = os.path.join(d, "collapsed.folded.txt")
    with open(col_path, "w", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n")
    cu = parse_folded(col_path)
    assert cu["total"] == 3 and cu["frames_kernel"] == 2 \
        and cu["frames_user"] == 1, "collapsed leaf classification wrong"
    lines2, st2 = collapse_perf_script(FIXTURE_PERF_SCRIPT_NEG)
    assert st2["kernel_frames"] == 1 and st2["kernel_unresolved"] == 0, \
        f"negative fixture kernel accounting wrong: {st2}"
    j2 = "\n".join(lines2)
    assert "_[k]" in j2 and "nosym_[k]" in j2, \
        "the real kernel DSO frame must still be marked"
    assert not any("_[k]" in l for l in lines2
                   if "nosym_[k]" not in l), \
        "user DSO frames (even under a kernel-ish path) must not be marked"
    assert all("badframe" not in l for l in lines2), \
        "a frame line without a (DSO) column must not be consumed"
    print("p320_reducer selftest ok: perf script parser — kernel DSO "
        "column is the ground truth (positive: _[k] markers, 0x kernel "
        "address reported as kptr-unreadable; negative: kernel-ish user "
        "path NOT marked, DSO-less frame line rejected)")
    # REAL perf script shapes found by the first CI run: a symbol containing spaces and several spaces between
    # the timestamp and the period; both used to split every sample into two bogus stacks and count none
    sp = ("fp    7194   546.863806:     500250 cpu-clock: \n"
          "\t    5d6d1e5ce5f6 std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>+0x6 (/x/bin/fp)\n"
          "\t    5d6d1e5da564 main+0x34 (/x/bin/fp)\n\n")
    lsp, stsp = collapse_perf_script(sp)
    assert stsp["samples"] == 1 and lsp == [
        "main+0x34;std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>+0x6 1"], (stsp, lsp)
    print("p320_reducer selftest ok: real perf script shapes (symbol with spaces, wide header) collapse to ONE root-first stack, one sample")
    # REAL perf script header forms: comm, pid or tid/tgid, OPTIONAL [cpu],
    # timestamp, then the event name with its own colon — all must MATCH.
    for hdr in ("g1_wild_judge 1234 [001] 100.000000: cpu-clock:",
                "g1_wild_judge 1234/1234 [002] 100.002000: cpu-clock:",
                "g1_wild_judge 1234/1234 612772.832086: cpu-clock:",
                "fp 1234 1234 612772.832086: cpu-clock:"):
        assert _PS_HEADER_RE.match(hdr), \
            f"real perf script header must be recognised: {hdr!r}"
    # NON-headers: frame lines, report-table rows, headers missing the
    # timestamp or the event — must NOT be counted as samples.
    for hdr in ("        ffffffff81001234 _raw_spin_lock+0x1a "
                "([kernel.kallsyms])",
                "    62.50%  sefer_judge    [.] sefer_alloc::depot_pop",
                "g1_wild_judge 1234 [001]:",
                "g1_wild_judge 1234 [001] 100.000000:"):
        assert not _PS_HEADER_RE.match(hdr), \
            f"non-header line must not be recognised as a sample: {hdr!r}"
    # CLI-INDEPENDENT end-to-end: tid/tgid header WITHOUT the [cpu] column
    # still produces one counted sample with the DSO kernel attribution
    # intact (source AND kernel preserved in the folded stacks).
    lines3, st3 = collapse_perf_script(
        "fp 1234/1234 612772.832086: cpu-clock:\n"
        "        ffffffff81001234 _raw_spin_lock+0x1a ([kernel.kallsyms])\n"
        "        7f0e4c00abcd main+0x10 (/opt/bin/fp)\n")
    assert st3["samples"] == 1 and st3["kernel_frames"] == 1 \
        and st3["kernel_unresolved"] == 0, f"tid/tgid stats wrong: {st3}"
    assert lines3 == ["main+0x10;_raw_spin_lock+0x1a_[k] 1"], \
        f"tid/tgid fixture must collapse with kernel + source frames: {lines3}"
    print("p320_reducer selftest ok: perf script HEADER forms (comm + "
          "pid|tid/tgid + optional [cpu] + timestamp + event) matched, "
          "timestamp/event-less lines rejected; tid/tgid no-cpu sample "
          "collapses to source + _[k] kernel frames")
    assert "PROFILE UNAVAILABLE" not in md1
    for frag in ("TIMED campaign", "UNDER SAMPLING",
                 "| grow64 | sefer |", "`_raw_spin_lock`",
                 "12.00% `[kernel.kallsyms]` `[k] _raw_spin_lock`",
                 "page-fault path",
                 "unknown FRAME OCCURRENCES 0 of 228 frames (0.00% frame "
                 "share)",
                 "unknown-LEAF samples 0 of 80 samples (0.00% leaf-sample "
                 "share)",
                 "perf annotate top-8 (fp build, representative rep-15 "
                 "perf.data): 1/8 present, 7 missing.",
                 "objdump top-8 (plain no-FP build): 1/8 present, "
                 "7 missing.",
                 "Callgrind top-8 self-Ir annotations (plain build, scale "
                 "0.25; raw callgrind.out via p320_cg_extract — exact per-"
                 "function self Ir and per-position cost, NOT file-scoped): "
                 "2/8 present, 6 missing.",
                 "slot 1: fn `sefer_alloc::inner` in `/src/inner.rs`: self Ir "
                 "100, 1 positions, hottest position Ir 100 at ('7',)",
                 "slot 2: fn `sefer_alloc::depot_pop` in `/src/depot.rs`: "
                 "self Ir 51, 4 positions, hottest position Ir 30 at ('10',)",
                 "slot 3: missing (selection 't' (self Ir 2) produced an "
                 "empty/degenerate per-instruction annotation",
                 "top instruction 41.670 %"):
        assert frag in md1, f"report missing {frag!r}"
    t = parse_folded(os.path.join(folded_dir, "grow64-sefer.folded.txt"))
    assert t["total"] == 80 and t["fault"] == 8 and t["fault"] == 8
    assert t["frames_kernel"] == 20 and t["frames_user"] == 60
    assert t["rows"][0][0] == "sefer_alloc" and t["rows"][0][1] == 40
    assert t["rows"][0][2] == 0 and t["rows"][0][3] == 80
    assert t["rows"][1][0] == "memcpy" and t["rows"][1][1] == 20
    assert t["rows"][2][0] == "_raw_spin_lock" and t["rows"][2][2] == 12
    rows = parse_perf_report(os.path.join(reports_dir,
                                          "grow64-sefer.report.txt"))
    assert rows[0] == (62.5, "sefer_judge", "[.] sefer_alloc::depot_pop")
    assert rows[1][1] == "[kernel.kallsyms]"
    assert id_["inferno_collapse_perf"] == "inferno 0.11.7" \
        and id_["inferno_diff_folded"] == id_["inferno_flamegraph"] \
        == "inferno 0.11.7" \
        and "inferno_fold" not in id_ \
        and len({"inferno_collapse_perf", "inferno_diff_folded",
                 "inferno_flamegraph"} & set(id_)) == 3, \
        "inferno version keys must be distinct per installed command " \
        "(no inferno-fold: that CLI does not exist)"
    # --sum-folded: deterministic summation of several folded files into a
    # sorted, aggregated output (the workflow's canonical aggregate step).
    sum_dir = os.path.join(d, "sum")
    os.makedirs(sum_dir)
    in_paths = []
    for rep, body in enumerate(("main;a 10\nmain;b 5\n",
                                "main;b 7\nmain;a 2\nmain;c 1\n",
                                "main;a 3\n"), 1):
        p = os.path.join(sum_dir, f"rep{rep}.folded.txt")
        with open(p, "w", encoding="utf8") as f:
            f.write(body)
        in_paths.append(p)
    out_path = os.path.join(sum_dir, "cell.folded.txt")
    n_syms = sum_folded(out_path, in_paths)
    with open(out_path, "r", encoding="utf8") as f:
        summed = f.read()
    assert summed == "main;a 15\nmain;b 12\nmain;c 1\n" \
        and n_syms == 3, f"sum_folded wrong: {summed!r}"
    assert sum_folded(out_path, list(reversed(in_paths))) == 3 \
        and open(out_path, encoding="utf8").read() == summed, \
        "sum_folded is not input-order-independent"
    bad = os.path.join(sum_dir, "bad.folded.txt")
    with open(bad, "w", encoding="utf8") as f:
        f.write("not a folded line\n")
    try:
        sum_folded(os.path.join(sum_dir, "x.txt"), [bad])
        raise SystemExit("sum_folded accepted a malformed line")
    except SystemExit as e:
        assert "not a folded stack line" in str(e)
    print("p320_reducer selftest ok: --sum-folded sums the cell's folded "
          "files into a sorted aggregate (order-independent, malformed "
          "lines rejected)")
    print("p320_reducer selftest ok: folded + perf-report parsing give "
          "top-25 self tables with user/kernel split and fault-path share")
    print("p320_reducer selftest: fixture grow64/sefer table excerpt")
    lines = md1.splitlines()
    i = lines.index("### grow64")
    for l in lines[i:i + 12]:
        print("  | " + l)
    print("p320_reducer selftest ok: deterministic report + CSV built twice, "
          "byte-equal")

    # ── negative controls ──────────────────────────────────────────────────
    def parse_machine_fixture(text, fb=False):
        d2 = tempfile.mkdtemp(prefix="p320_selftest_m_")
        with open(os.path.join(d2, "machine.txt"), "w", encoding="utf8") as f:
            f.write(text)
        if fb:
            with open(os.path.join(d2, "perf_fallback.txt"), "w",
                      encoding="utf8") as f:
                f.write("perf record -e cpu-clock failed: permission denied")
        return parse_identity(os.path.join(d2, "machine.txt"))

    def neg(name, mutate):
        recs, machine = _fixture_records(False, "a" * 64, "g1_wild_judge"), \
            _fixture_machine()
        recs = [json.loads(json.dumps(r)) for r in recs]
        recs, machine = mutate(recs, machine)
        try:
            id2 = parse_machine_fixture(machine)
            validate_records(recs, id2, profiled=False)
            bad = pair_checksum_check(recs)
            assert not bad, "pair checksum: " + "; ".join(bad)
        except (AssertionError, ValueError, SystemExit) as e:
            print(f"p320_reducer selftest ok: {name} rejected "
                  f"({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_reducer selftest: {name} was NOT rejected")

    def drop_last(recs2, m2):
        return recs2[:-1], m2

    def swap_arm(recs2, m2):
        recs2[1]["arm"] = "sefer"   # rep 1 pair must be (sefer, mi)
        return recs2, m2

    def bad_sha(recs2, m2):
        recs2[0]["bin_sha256"] = "c" * 64
        return recs2, m2

    def profiled_flag(recs2, m2):
        recs2[0]["profiled"] = True
        return recs2, m2

    def bad_pair(recs2, m2):
        for r in recs2:
            if r["scenario"] == "wild" and r["rep"] == 3 \
                    and r["arm"] == "sefer":
                r["data"]["checksum"] += 1
                r["stdout"] = json.dumps(r["data"])
        return recs2, m2

    def bad_scale(recs2, m2):
        recs2[0]["data"]["scale"] = 0.5
        recs2[0]["stdout"] = json.dumps(recs2[0]["data"])
        return recs2, m2

    def bad_ns(recs2, m2):
        recs2[0]["data"]["ns_per_op"] = 0.0
        recs2[0]["stdout"] = json.dumps(recs2[0]["data"])
        return recs2, m2

    def bad_keys(recs2, m2):
        del recs2[0]["data"]["checksum"]
        recs2[0]["stdout"] = json.dumps(recs2[0]["data"])
        return recs2, m2

    def bad_thp(recs2, m2):
        m2 = m2.replace("THP enabled: always [madvise] never",
                        "THP enabled: always madvise never")
        return recs2, m2

    def bad_sampling(recs2, m2):
        m2 = m2.replace("sampling: yes", "sampling: no (perf missing)")
        return recs2, m2   # no perf_fallback.txt -> must be rejected

    neg("179 records (one missing)", drop_last)
    neg("ABBA/BAAB arm order broken", swap_arm)
    neg("record binary sha != machine plain sha", bad_sha)
    neg("timed record flagged profiled", profiled_flag)
    neg("pair checksum divergence", bad_pair)
    neg("scale echo != 1", bad_scale)
    neg("ns_per_op not positive", bad_ns)
    neg("judge key set broken", bad_keys)
    neg("THP readback without brackets", bad_thp)
    def dup_identical(recs2, m2):
        # repeated IDENTICAL lines are allowed
        return recs2, m2 + "cpu: AMD Ryzen 9 7950X (32 logical cores)\n"

    def dup_conflict(recs2, m2):
        return recs2, m2 + "os: Linux other\n"

    def dup_sha(recs2, m2):
        return recs2, m2 + "plain binary sha256: " + "a" * 64 + "\n"

    neg("sampling no without perf_fallback.txt", bad_sampling)
    id_dup = parse_machine_fixture(_fixture_machine() +
                                   "cpu: AMD Ryzen 9 7950X (32 logical cores)\n")
    assert id_dup["cpu"] == "AMD Ryzen 9 7950X (32 logical cores)"
    print("p320_reducer selftest ok: repeated IDENTICAL machine.txt lines "
          "(cpu) accepted, value preserved")
    neg("conflicting duplicate machine.txt key (os)", dup_conflict)
    neg("duplicate binary sha (must stay exactly one each)", dup_sha)
    parse_machine_fixture(_fixture_machine() +
                          "inferno-flamegraph: inferno 0.11.7\n")
    print("p320_reducer selftest ok: identical duplicate inferno key "
          "accepted")

    # per-cell position-imbalance negative control: keep the cell total at
    # 16 but break the 8/8 per-position split (flip one 0 and one 1).
    def imbalance(recs2, m2):
        a = next(r for r in recs2 if r["scenario"] == "grow64"
                 and r["arm"] == "sefer" and r["pos"] == 0)
        b = next(r for r in recs2 if r["scenario"] == "grow64"
                 and r["arm"] == "sefer" and r["pos"] == 1)
        a["pos"], b["pos"] = 1, 0
        return recs2, m2

    neg("per-cell position imbalance", imbalance)

    # profiled-campaign negatives
    def negp(name, mutate):
        recs = _fixture_records(True, "b" * 64, "fp")
        recs = [json.loads(json.dumps(r)) for r in recs]
        recs = mutate(recs)
        try:
            validate_records(recs, id_, profiled=True)
            bad = pair_checksum_check(recs)
            assert not bad, "pair checksum: " + "; ".join(bad)
        except (AssertionError, ValueError, SystemExit) as e:
            print(f"p320_reducer selftest ok: {name} rejected "
                  f"({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_reducer selftest: {name} was NOT rejected")

    def p_sha(recs2):
        recs2[0]["bin_sha256"] = "a" * 64   # plain sha in the profiled campaign
        return recs2

    def p_name(recs2):
        recs2[0]["perf_data"] = "grow64-sefer.perf.data"   # no .<rep>.
        return recs2

    def p_dup(recs2):
        recs2[1]["perf_data"] = recs2[0]["perf_data"]
        return recs2

    def p_freq(recs2):
        pa = recs2[0]["perf_argv"]
        pa[pa.index("-F") + 1] = "997"
        return recs2

    # the DRIVER's own validate_record must also reject the mutated record
    def negdrv(name, mutate):
        rec = json.loads(json.dumps(
            _fixture_records(True, "b" * 64, "/opt/judges/fp")[0]))
        mutate(rec)
        try:
            p320_driver.validate_record(rec, rec["argv"], name)
        except (SystemExit, AssertionError, ValueError, KeyError) as e:
            print(f"p320_reducer selftest ok: {name} rejected by "
                  f"driver validate_record ({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_reducer selftest: {name} was NOT rejected")

    def drv_relative(rec):
        rec["perf_argv"][rec["perf_argv"].index("--") + 1] = "fp"

    def drv_suffix(rec):
        rec["perf_argv"][rec["perf_argv"].index("--") + 2] = "mi"

    negp("profiled record with plain sha", p_sha)
    negp("perf_data name wrong (rep mismatch)", p_name)
    negp("duplicate perf_data across launches", p_dup)
    negp("perf_argv -F != requested 1999", p_freq)
    negdrv("perf_argv relative judge path", drv_relative)
    negdrv("perf_argv suffix not scenario/arm/seed/scale", drv_suffix)

    # positive: sampling no WITH the fallback file parses and carries reason
    m3 = _fixture_machine("no").replace("sampling: no", "sampling: no (perf missing)")
    id3 = parse_machine_fixture(m3, fb=True)
    assert id3["sampling"] == "no" and "permission denied" in id3["fallback"]
    md3 = build_report(os.path.join(d, "raw.jsonl"), None, None, None)
    assert "PROFILE UNAVAILABLE" in md3
    print("p320_reducer selftest ok: sampling-no with explicit "
          "perf_fallback.txt reason accepted; report says PROFILE "
          "UNAVAILABLE distinctly")
    print("p320_reducer selftest: all controls passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="TIMED raw.jsonl or .gz "
                                             "(plain build, bare judge)")
    ap.add_argument("--profile", help="PROFILED raw.jsonl or .gz (fp build "
                                      "under perf cpu-clock, own perf.data "
                                      "per launch)")
    ap.add_argument("--report", help="Markdown report path (write / compare)")
    ap.add_argument("--csv", help="deterministic summary CSV path")
    ap.add_argument("--folded", help="optional directory of aggregated "
                                     "<scenario>-<arm>.folded.txt files")
    ap.add_argument("--reports", help="optional directory of saved "
                                      "<scenario>-<arm>.report.txt perf "
                                      "report tables (parsed, not linked)")
    ap.add_argument("--annotate", help="optional directory of gzipped "
                                       "<scenario>-<arm>.<i>.<sym>.txt.gz "
                                       "perf annotate top-8 excerpts (parsed "
                                       "with the missing markers)")
    ap.add_argument("--objdump", help="optional directory of gzipped "
                                      "<scenario>-<arm>.<i>.<sym>.txt.gz "
                                      "objdump -d -C top-8 disassembly "
                                      "excerpts (parsed with the "
                                      "not-found markers)")
    ap.add_argument("--cg-annotate", help="optional directory of gzipped "
                                          "cg_<scenario>-<arm>.<i>.<sym>."
                                          "annotation.txt.gz Callgrind "
                                          "top-8 sections (parsed with the "
                                          "missing markers)")
    ap.add_argument("--check", action="store_true",
                    help="byte-compare freshly built report (and CSV) "
                         "against the pre-existing files without overwriting")
    ap.add_argument("--sum-folded", nargs="+", metavar="PATH",
                    help="reducer-only mode: --sum-folded OUT INPUT... "
                         "deterministically sums the INPUT folded-stack "
                         "files (dict stack -> sum) into the sorted OUT")
    ap.add_argument("--collapse-script", nargs="+", metavar="PATH",
                    help="reducer-only mode: --collapse-script OUT INPUT... "
                         "collapses the INPUT saved `perf script` files "
                         "(kernel DSO -> _[k], 0x kernel addr -> "
                         "[unknown]_[k]) into the sorted OUT folded file")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if args.collapse_script:
        if len(args.collapse_script) < 2 or args.input:
            ap.error("--collapse-script takes exactly one OUT path followed "
                     "by at least one INPUT perf-script file (and no "
                     "timed-raw input)")
        collapse_script(args.collapse_script[0], args.collapse_script[1:])
        return
    if args.sum_folded:
        if len(args.sum_folded) < 2 or args.input:
            ap.error("--sum-folded takes exactly one OUT path followed by "
                     "the INPUT folded files (and no timed-raw input)")
        n = sum_folded(args.sum_folded[0], args.sum_folded[1:])
        print(f"p320 --sum-folded: wrote {args.sum_folded[0]} "
              f"({n} distinct stacks from {len(args.sum_folded) - 1} "
              "inputs)")
        return
    if not args.input:
        ap.error("timed raw input required (or --selftest)")
    if args.check:
        assert args.report, "--check requires --report"
        ok = check(args.input, args.profile, args.folded, args.reports,
                   args.report, args.csv, args.annotate, args.objdump,
                   args.cg_annotate)
        assert ok, f"--check: mismatch for {args.input}"
        print(f"p320 --check: ok ({args.input})")
        return
    md = build_report(args.input, args.profile, args.folded, args.reports,
                      args.annotate, args.objdump, args.cg_annotate)
    sys.stdout.write(md)
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(md)
    if args.csv:
        with open(args.csv, "w", encoding="utf8", newline="") as f:
            f.write(build_csv(args.input, args.profile, args.folded,
                              args.reports))


if __name__ == "__main__":
    main()
