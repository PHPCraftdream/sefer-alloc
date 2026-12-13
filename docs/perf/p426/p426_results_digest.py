#!/usr/bin/env python3
"""P426 committed-reproducibility results digest (task #408). Stdlib only.
Run ONLY as `python -B -I docs/perf/p426/p426_results_digest.py`.
Reads ONLY `docs/perf/p426/results/` (the two committed scenario job dirs
`growmix` and `grow64`: loose files + manifest.sha256 sidecar + JSONL gz
packs) — never any machine path, nor CI digest.txt/reduce_clean.txt.
Reuses (never re-implements) the shared P426 helpers (imported by inserting
THIS script's dir on sys.path, required under -I): p426_callgrind
parse_callgrind/check_window/impl_window/marker_inclusive_ir, and
p426_slot_tools strict_json_loads/load_judge/check_arm/run_reduce_clean.
Fail-closed validation (any deviation exits nonzero):
  - exactly the two scenario job dirs; per job the exact committed file set;
  - diag_order.txt == rep1 sefer / rep2 mi; bin.sha256 = two distinct 64-hex
    hashes; machine.txt identifiers (scenario, toggle, git HEAD, host, rustc,
    valgrind, cpu, MemTotal, THP, Cargo.lock hash) with git HEAD EQUAL across
    jobs (the only cross-job equality claimed — binaries are per-scenario
    builds); marker_symbols.txt exactly one symbol matching the toggle;
    manifest.sha256 content: every loose file's sha256 equals its sidecar
    hash and every packaged record's hash equals both pack entry and sidecar;
  - per profile (4 per job + 2 smoke): independent check_window (marker
    unique, explicit calls=1, self Ir > 0, reachability, self-sum == total,
    marker inclusive == total, sanity 1e5..1e12), load_judge (13 slow-path +
    7 flush counters, exact scope, P421 phase_deltas), impl_window + check_arm
    identity, exact cmd: line, and per-(object, function) self-Ir table whose
    sum equals the collected total;
  - clean series: exactly 20 pairs per scenario from rec_clean_pack (record
    fields agree with the filename), run through run_reduce_clean on a temp
    copy (intra-pair checksum equality, ns_per_op > 0, scale 1).
Output: --write (default) regenerates the Markdown block between the exact
markers in docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md (creating
it if absent) and writes the sibling _summary.csv; --check-report REPORT.md
byte-compares the block without altering any output. Displayed object names
in self-Ir tables are redacted basename labels; original object-key identity
is preserved for accounting and raw Callgrind files stay verbatim.
Units: Ir = instruction count (NOT time), ns_per_op = nanoseconds per
operation; all paired ratios UNITLESS with named numerator/denominator;
Callgrind reps are deterministic (equal values are exact repeats, NOT
independent sampling). No GO/NO-GO threshold is computed; the inherited
P425 §10 / P380 §7 bounds are quoted VERBATIM and scope a LATER runtime
candidate only (P426 design §8). Build features come from the slot source
(docs/perf/p426/p426_slot.yml), not from bin.sha256.
"""

import argparse
import base64
import binascii
import csv
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)   # required under -I: import the sibling modules

from p426_callgrind import (  # noqa: E402
    MARKER_PREFIX,
    Fail,
    check_window,
    impl_window,
    marker_inclusive_ir,
    parse_callgrind,
)
from p426_slot_tools import (  # noqa: E402
    check_arm,
    load_judge,
    run_reduce_clean,
    strict_json_loads,
)

RESULTS_DIR = os.path.join(_HERE, "results")
REPORT_PATH = os.path.abspath(os.path.join(_HERE, "..",
    "P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md"))
CSV_PATH = os.path.abspath(os.path.join(_HERE, "..",
    "P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS_summary.csv"))
GENERATOR_REL = "docs/perf/p426/p426_results_digest.py"
REPORT_REL = "docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md"
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"

BEGIN_MARK = ("<!-- BEGIN GENERATED P426 RESULTS "
              "(docs/perf/p426/p426_results_digest.py, verbatim) -->")
END_MARK = "<!-- END GENERATED P426 RESULTS -->"

SCENARIOS = ("growmix", "grow64")
ARMS = ("sefer", "mi")
DIAG_SCALE = "0.125"
CLEAN_SCALE = 1.0
DF = 19                                   # 20 paired ratios -> df = 19
T_CRIT_95_DF19 = 2.0930240544082634       # two-sided 95% Student-t critical value

# Slot source (docs/perf/p426/p426_slot.yml) build definitions. bin.sha256
# carries ONLY executable hashes; these feature strings are the slot's own
# recorded build identities, reported as such (not measured from binaries).
CLEAN_FEATURES = "production internals"
DIAG_FEATURES = "production internals bench-internals alloc-decommit"

# Exact job-dir file set of the committed-reproducibility format.
def job_files(scenario: str) -> set:
    names = {
        "bin.sha256", "diag_order.txt", "machine.txt", "manifest.sha256",
        "marker_symbols.txt",
        "rec_clean_pack.jsonl.gz", "raw_clean_pack.jsonl.gz",
        "raw_diag_pack.jsonl.gz", "raw_smoke_pack.jsonl.gz",
        "valgrind_pack.jsonl.gz", "smoke_valgrind_pack.jsonl.gz",
    }
    for rep in (1, 2):
        for arm in ARMS:
            names.add(f"callgrind_{scenario}_{arm}_rep{rep}.out")
            names.add(f"judge_{scenario}_{arm}_rep{rep}.json")
            names.add(f"smoke_callgrind_{arm}.out")
    return names

PACKS = ("rec_clean_pack.jsonl.gz", "raw_clean_pack.jsonl.gz",
         "raw_diag_pack.jsonl.gz", "raw_smoke_pack.jsonl.gz",
         "valgrind_pack.jsonl.gz", "smoke_valgrind_pack.jsonl.gz")

HEX64 = set("0123456789abcdef")
_CLEAN_SRC_RE = re.compile(
    r"rec_clean_([^_]+)_([^_]+)_rep([0-9]+)\.json")
# Inherited GO/NO-GO bounds, VERBATIM from P426 design §8 (P425 §10 / P380 §7).
# Quoted in the report prose only; scoped to a LATER runtime candidate; the
# digest itself computes NO threshold.
VERBATIM_INHERITED_BOUNDS = """\
> - **GO (parity), per scenario/host cell:** paired sefer/mi time ratio with the
>   candidate enabled has 95% upper bound ≤ 1.1 (point ≤ 1.1 required), with the
>   `ctl/b` control interval containing 1. Cells: the five small scenarios
>   (`grow64`, `growmix`, `regrow`, `wild`, `phase`), plus `large`/`vecgrow`
>   no-regression controls within control noise.
> - **Peak RSS guard, per cell vs base `b`:** breach only when
>   **ratio > 1.10 AND delta > 64 MiB** (P380 §7 phrased as pass = ratio ≤ +10%
>   OR delta ≤ +64 MiB; the OPEN_ITEMS #387/P419 text uses the breach form).
> - Rows per host, never pooled. Any flush-path candidate additionally needs the
>   L-4 and partial-prepare oracles green (P380 §7)."""

# --- Small fail-closed helpers -------------------------------------------------

def _hex64(s: str, what: str) -> str:
    return _hexn(s, 64, what)

def _hexn(s: str, n: int, what: str) -> str:
    if len(s) != n or any(c not in HEX64 for c in s):
        raise Fail(f"{what}: not a lowercase {n}-hex hash: {s!r}")
    return s

def _sha256_bytes(data: bytes, what: str) -> str:
    return _hex64(hashlib.sha256(data).hexdigest(), what)

def _sha256_file(path: str, what: str) -> str:
    with open(path, "rb") as fh:
        return _sha256_bytes(fh.read(), what)

def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="strict") as fh:
        return fh.read()

def _nul(x) -> str:
    """Counter value as text; the mi arm records JSON null."""
    return "null" if x is None else str(x)

def _fmt(x: float, nd: int = 6) -> str:
    return f"{x:.{nd}f}"

def _pct(numer: int, denom: int) -> str:
    """Percent share WITH the numerator and denominator spelled out."""
    if denom <= 0:
        raise Fail("percent denominator must be positive")
    return f"{100.0 * numer / denom:.2f}% ({numer} / {denom})"

def _display_labels(table):
    """Display object labels = redacted basenames of the original object keys
    (absolute machine paths never rendered); basename collisions get a
    deterministic ordinal suffix; original (object, function) identities are
    preserved for accounting, so nothing is ever merged."""
    counts, labels = {}, {}
    for obj in sorted(set(k[0] for k in table)):
        b = os.path.basename(obj) or obj
        counts[b] = counts.get(b, 0) + 1
        labels[obj] = b if counts[b] == 1 else f"{b}#{counts[b]}"
    return labels

def _median(ratios):
    return statistics.median(ratios)

def _log_stats(ratios):
    """Geomean and two-sided 95% Student-t interval over log ratios (df=19)."""
    if len(ratios) != 20:
        raise Fail(f"clean CI needs exactly 20 paired ratios, got {len(ratios)}")
    logs = [math.log(r) for r in ratios]
    mean = statistics.fmean(logs)
    stdev = statistics.stdev(logs)           # sample sd, n-1 = df 19
    half = T_CRIT_95_DF19 * stdev / math.sqrt(len(logs))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)

def _pack_lines(path: str):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="strict") as fh:
        text = fh.read()
    if not text.endswith("\n"):
        raise Fail(f"{path}: pack file does not end with a newline")
    return text.splitlines()

def _decode_entry(entry, path: str, lineno: int):
    """Validate one `{source, sha256, content_b64}` pack entry; return
    (source_name, decoded_bytes)."""
    what = f"{path} line {lineno}"
    if not isinstance(entry, dict):
        raise Fail(f"{what}: pack entry is not a JSON object")
    if set(entry.keys()) != {"source", "sha256", "content_b64"}:
        raise Fail(f"{what}: pack entry keys must be exactly "
                   f"{{source, sha256, content_b64}}, got {sorted(entry.keys())}")
    src, h, b64 = entry["source"], entry["sha256"], entry["content_b64"]
    if not isinstance(src, str) or not src or "/" in src or "\\" in src \
            or src in (".", ".."):
        raise Fail(f"{what}: invalid source name {src!r}")
    _hex64(h, f"{what} sha256 field")
    if not isinstance(b64, str):
        raise Fail(f"{what}: content_b64 not a string")
    try:
        data = base64.b64decode(b64.encode("ascii"), validate=True)
    except (binascii.Error, ValueError) as e:
        raise Fail(f"{what}: content_b64 not valid base64: {e}") from None
    if _sha256_bytes(data, what) != h:
        raise Fail(f"{what}: per-record hash mismatch: entry sha256 field "
                   f"{h} != sha256(decoded content)")
    return src, data

# --- Job intake (committed-reproducibility format) -----------------------------

def _packaged_name_ok(scenario: str, name: str) -> bool:
    """Packaged record/log source names inside the manifest sidecar."""
    pats = (
        (f"rec_clean_{scenario}_", ".json"),
        (f"raw_clean_{scenario}_", ".txt"),
        (f"raw_diag_{scenario}_", ".txt"),
        (f"valgrind_{scenario}_", ".log"),
        ("raw_smoke_diag_", ".txt"),
        ("raw_smoke_clean_", ".txt"),
        ("smoke_valgrind_", ".log"),
    )
    for pre, suf in pats:
        if name.startswith(pre) and name.endswith(suf):
            return True
    return False

def _parse_manifest(scenario: str, jobdir: str):
    """manifest.sha256 -> {name: (hash, pack_or_None)}; validate formatting."""
    path = os.path.join(jobdir, "manifest.sha256")
    entries = {}
    for lineno, raw in enumerate(_read_text(path).splitlines(), 1):
        line = raw.rstrip("\n")
        if not line.strip():
            raise Fail(f"{path}:{lineno}: blank line not allowed")
        pack = None
        if "(packaged in " in line:
            head, rest = line.split("(packaged in ", 1)
            if not rest.endswith(")"):
                raise Fail(f"{path}:{lineno}: unterminated packaged-in note")
            pack = rest[:-1].strip()
            line = head
        elif "(gzip payload)" in line:
            line = line.replace("(gzip payload)", "").rstrip()
        parts = line.split()
        if len(parts) != 2:
            raise Fail(f"{path}:{lineno}: expected '<64hex>  <filename>'")
        h, name = _hex64(parts[0], f"{path}:{lineno}"), parts[1]
        if name in entries:
            raise Fail(f"{path}:{lineno}: duplicate manifest entry {name!r}")
        if name not in job_files(scenario) and not _packaged_name_ok(
                scenario, name):
            raise Fail(f"{path}:{lineno}: manifest names file {name!r} that "
                       f"is not part of the committed {scenario} format")
        entries[name] = (h, pack)
    # manifest.sha256 cannot list itself; every other committed file must.
    expected = job_files(scenario) - {"manifest.sha256"}
    missing = expected - set(entries)
    if missing:
        raise Fail(f"{path}: manifest missing entries for {sorted(missing)}")
    return entries

def _load_pack(scenario: str, jobdir: str, manifest, pack_name: str):
    """Load + hash-validate one pack; return {source_name: decoded_bytes}."""
    path = os.path.join(jobdir, pack_name)
    if _sha256_file(path, path) != manifest[pack_name][0]:
        raise Fail(f"{path}: on-disk sha256 != manifest sidecar hash")
    got = {}
    for lineno, line in enumerate(_pack_lines(path), 1):
        entry = strict_json_loads(line, f"{path} line {lineno}")
        src, data = _decode_entry(entry, path, lineno)
        if src in got:
            raise Fail(f"{path}: duplicate source name {src!r}")
        mh, mp = manifest[src]
        if mp != pack_name:
            raise Fail(f"{path}: source {src!r} sidecar says packaged in "
                       f"{mp!r}, found in {pack_name!r}")
        if mh != entry["sha256"]:
            raise Fail(f"{path}: source {src!r} per-record hash != sidecar "
                       f"manifest hash")
        got[src] = data
    expected = {n for n, (_h, p) in manifest.items() if p == pack_name}
    if set(got) != expected:
        raise Fail(f"{path}: packaged source set != manifest sidecar set "
                   f"(missing={sorted(expected - set(got))}, "
                   f"extra={sorted(set(got) - expected)})")
    return got

def _load_loose(scenario: str, jobdir: str, manifest):
    packed = {n for n, (_h, p) in manifest.items() if p is not None}
    for name in sorted(set(manifest) - packed):
        path = os.path.join(jobdir, name)
        if _sha256_file(path, path) != manifest[name][0]:
            raise Fail(f"{path}: on-disk sha256 != manifest sidecar hash")

def _parse_diag_order(scenario: str, jobdir: str):
    path = os.path.join(jobdir, "diag_order.txt")
    lines = _read_text(path).splitlines()
    if lines != ["1 sefer", "2 mi"]:
        raise Fail(f"{path}: must be exactly '1 sefer' then '2 mi' (rep1 leader "
                   f"sefer, rep2 leader mi), got {lines!r}")

def _parse_bin_sha256(scenario: str, jobdir: str):
    path = os.path.join(jobdir, "bin.sha256")
    lines = _read_text(path).splitlines()
    if len(lines) != 2:
        raise Fail(f"{path}: must carry exactly two executable hashes")
    hashes = {}
    for ln in lines:
        parts = ln.split()
        if len(parts) != 2:
            raise Fail(f"{path}: malformed line {ln!r}")
        h, p = _hex64(parts[0], path), parts[1]
        if p != f"target/p426-slot-{scenario}/vj-clean" and \
                p != f"target/p426-slot-{scenario}/vj-diag":
            raise Fail(f"{path}: unexpected executable path {p!r}")
        if p in hashes:
            raise Fail(f"{path}: duplicate entry for {p!r}")
        hashes[p] = h
    if len(set(hashes.values())) != 2:
        raise Fail(f"{path}: clean and diag executables must be DISTINCT "
                   "binaries (distinct hashes)")
    return hashes

def _parse_machine(scenario: str, jobdir: str):
    path = os.path.join(jobdir, "machine.txt")
    fields = {}
    for raw in _read_text(path).splitlines():
        if not raw.strip():
            continue
        if ":" not in raw:
            raise Fail(f"{path}: malformed line {raw!r}")
        key, val = raw.split(":", 1)
        key, val = key.strip(), val.strip()
        if key in fields:
            raise Fail(f"{path}: duplicate field {key!r}")
        fields[key] = val
    for req in ("scenario", "toggle", "git HEAD", "runner host", "rustc",
                "valgrind", "cpu", "MemTotal", "THP enabled",
                "Cargo.lock SHA-256"):
        if req not in fields:
            raise Fail(f"{path}: missing required field {req!r}")
    if fields["scenario"] != scenario:
        raise Fail(f"{path}: scenario {fields['scenario']!r} != job dir "
                   f"{scenario!r}")
    if fields["toggle"] != f"*{MARKER_PREFIX}{scenario}_interval*":
        raise Fail(f"{path}: toggle {fields['toggle']!r} != slot toggle for "
                   f"{scenario}")
    head = fields["git HEAD"]
    _hexn(head, 40, f"{path} git HEAD")
    cl = fields["Cargo.lock SHA-256"]
    cl_parts = cl.split()
    if len(cl_parts) != 2 or cl_parts[1] != "Cargo.lock":
        raise Fail(f"{path}: Cargo.lock hash line malformed: {cl!r}")
    _hex64(cl_parts[0], f"{path} Cargo.lock hash")
    # machine.txt records NO OS field; OS provenance is inferred (workflow),
    # never claimed as machine.txt-recorded.
    fields["_cargo_lock_sha256"] = cl_parts[0]
    return fields

def _parse_marker_symbols(scenario: str, jobdir: str):
    path = os.path.join(jobdir, "marker_symbols.txt")
    lines = [ln for ln in _read_text(path).splitlines() if ln.strip()]
    marker = f"{MARKER_PREFIX}{scenario}_interval"
    if len(lines) != 1:
        raise Fail(f"{path}: toggle substring must match EXACTLY ONE symbol, "
                   f"got {len(lines)} lines")
    if marker not in lines[0]:
        raise Fail(f"{path}: symbol line does not contain the marker substring "
                   f"{marker!r}")
    return lines[0]

def _check_cmd_line(scenario: str, arm: str, rep: int, prof_path: str):
    """The Callgrind `cmd:` line must be the job's diag binary with the
    exact scenario/arm/rep/scale arguments (diag binary only)."""
    want = (f"cmd:  target/p426-slot-{scenario}/vj-diag "
            f"{scenario} {arm} 1 {DIAG_SCALE}")
    for line in _read_text(prof_path).splitlines():
        if line.startswith("cmd:"):
            if line.rstrip() != want.rstrip():
                raise Fail(f"{prof_path}: cmd line {line.strip()!r} != "
                           f"expected diag invocation {want.strip()!r}")
            return
    raise Fail(f"{prof_path}: no cmd: header line found")

def _profile_self_table(prof, label: str):
    """Per-(object, function) self-Ir table; assert its sum == the collected
    total for THIS profile (fail closed)."""
    table = dict(prof.self_ir)
    ssum = sum(table.values())
    if ssum != prof.total_ir:
        raise Fail(f"{label}: self-Ir table sum {ssum} != collected total "
                   f"Ir {prof.total_ir}")
    if prof.total_ir < 10 ** 5 or prof.total_ir > 10 ** 12:
        raise Fail(f"{label}: total Ir {prof.total_ir} outside the real sanity "
                   "bound [1e5, 1e12]")
    return table

def _one_profile(scenario: str, arm: str, rep: int, jobdir: str, label: str):
    prof_path = os.path.join(jobdir, f"callgrind_{scenario}_{arm}_rep{rep}.out")
    judge_path = os.path.join(jobdir, f"judge_{scenario}_{arm}_rep{rep}.json")
    marker = f"{MARKER_PREFIX}{scenario}_interval"
    _check_cmd_line(scenario, arm, rep, prof_path)
    prof = parse_callgrind(prof_path)
    mkey = check_window(prof, marker, label, allow_synthetic=False)
    # Re-assert the oracle invariants independently of check_window's path.
    if marker_inclusive_ir(prof, mkey) != prof.total_ir:
        raise Fail(f"{label}: marker inclusive Ir != collected total Ir")
    if prof.total_self_ir != prof.total_ir:
        raise Fail(f"{label}: self-Ir sum != collected total Ir")
    rec, counters, ops = load_judge(judge_path, scenario, arm, rep, DIAG_SCALE)
    check_arm(prof, counters, arm, mkey, label)   # impl_window identity/nulls
    _present, impl_calls = impl_window(prof, mkey)
    table = _profile_self_table(prof, label)
    return {"profile": prof, "mkey": mkey, "record": rec, "counters": counters,
            "ops": ops, "table": table, "total_ir": prof.total_ir,
            "marker_self_ir": prof.self_ir.get(mkey, 0),
            "impl_calls": impl_calls, "impl_present": _present,
            "find_calls_delta": counters["slow_path"]["slow_find_segment_calls"],
            "rescue_delta": counters["slow_path"]["slow_find_impl_forced_rescue_calls"],
            "window_oracle_ok": True, "identity_ok": True}

def _smoke_profile(scenario: str, arm: str, jobdir: str):
    path = os.path.join(jobdir, f"smoke_callgrind_{arm}.out")
    marker = f"{MARKER_PREFIX}{scenario}_interval"
    _check_cmd_line(scenario, arm, 1, path)
    prof = parse_callgrind(path)
    mkey = check_window(prof, marker, f"{scenario}/smoke/{arm}",
                        allow_synthetic=False)
    if marker_inclusive_ir(prof, mkey) != prof.total_ir:
        raise Fail(f"{scenario}/smoke/{arm}: marker inclusive != total")
    return {"total_ir": prof.total_ir, "marker_self_ir":
            prof.self_ir.get(mkey, 0), "window_oracle_ok": True}

def _validate_aux_packs(scenario: str, jobdir: str, manifest):
    """raw_clean / raw_diag / raw_smoke / valgrind packs: presence, per-record
    hashes (done in _load_pack) and coarse content-shape checks."""
    raw_clean = _load_pack(scenario, jobdir, manifest,
                           "raw_clean_pack.jsonl.gz")
    if len(raw_clean) != 40:
        raise Fail(f"{jobdir}: raw_clean_pack.jsonl.gz must carry exactly 40 "
                   f"records, got {len(raw_clean)}")
    for src, data in sorted(raw_clean.items()):
        if not src.startswith(f"raw_clean_{scenario}_") or not src.endswith(".txt"):
            raise Fail(f"{jobdir}: unexpected raw_clean source name {src!r}")
        rec = strict_json_loads(data.decode("utf-8"), src)
        if rec.get("scenario") != scenario or rec.get("arm") not in ARMS or \
                float(rec.get("scale", -1)) != CLEAN_SCALE:
            raise Fail(f"{jobdir}: raw_clean record {src!r} scenario/arm/scale "
                       "mismatch")
    raw_diag = _load_pack(scenario, jobdir, manifest, "raw_diag_pack.jsonl.gz")
    if len(raw_diag) != 4:
        raise Fail(f"{jobdir}: raw_diag_pack.jsonl.gz must carry exactly 4 "
                   f"records, got {len(raw_diag)}")
    for src, data in sorted(raw_diag.items()):
        text = data.decode("utf-8", errors="strict")
        if "RESULT " not in text:
            raise Fail(f"{jobdir}: raw_diag record {src!r} carries no RESULT "
                       "lines")
    _load_pack(scenario, jobdir, manifest, "valgrind_pack.jsonl.gz")
    smoke_pack = _load_pack(scenario, jobdir, manifest,
                            "smoke_valgrind_pack.jsonl.gz")
    if set(smoke_pack) != {f"smoke_valgrind_{a}.log" for a in ARMS}:
        raise Fail(f"{jobdir}: smoke_valgrind_pack.jsonl.gz source set unexpected: "
                   f"{sorted(smoke_pack)}")
    raw_smoke = _load_pack(scenario, jobdir, manifest, "raw_smoke_pack.jsonl.gz")
    for src in sorted(raw_smoke):
        if not src.startswith(("raw_smoke_diag_", "raw_smoke_clean_")):
            raise Fail(f"{jobdir}: unexpected raw_smoke source {src!r}")

def _clean_series(scenario: str, jobdir: str, manifest):
    """Extract the 20 clean pairs from the pack into a temp dir (records'
    scenario/arm/rep/scale validated against the source filename) and run the
    SHARED reducer run_reduce_clean on it."""
    pack = _load_pack(scenario, jobdir, manifest, "rec_clean_pack.jsonl.gz")
    if len(pack) != 40:
        raise Fail(f"{jobdir}: rec_clean_pack.jsonl.gz must carry exactly 40 "
                   f"records, got {len(pack)}")
    tmp = tempfile.mkdtemp(prefix=f"p426_reduce_{scenario}_")
    try:
        for src, data in sorted(pack.items()):
            m = _CLEAN_SRC_RE.fullmatch(src)
            if m is None or m.group(1) != scenario or m.group(2) not in ARMS:
                raise Fail(f"{jobdir}: clean source name {src!r} does not parse "
                           "as rec_clean_<scenario>_<arm>_rep<N>.json")
            rep = int(m.group(3))
            if not 1 <= rep <= 20:
                raise Fail(f"{jobdir}: clean source {src!r} rep out of 1..20")
            rec = strict_json_loads(data.decode("utf-8"), src)
            if rec.get("scenario") != scenario or rec.get("arm") != m.group(2) \
                    or rec.get("rep") != rep:
                raise Fail(f"{jobdir}: record content of {src!r} disagrees with "
                           "its filename scenario/arm/rep")
            if float(rec.get("scale", -1)) != CLEAN_SCALE:
                raise Fail(f"{jobdir}: clean record {src!r} not at scale 1")
            t = rec.get("ns_per_op")
            if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
                raise Fail(f"{jobdir}: clean record {src!r} ns_per_op missing or "
                           "not positive")
            with open(os.path.join(tmp, src), "wb") as fh:
                fh.write(data)
        rep_ratios = run_reduce_clean(scenario, tmp)   # shared reducer
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if [rep for rep, _r in rep_ratios] != list(range(1, 21)):
        raise Fail(f"{jobdir}: reducer returned reps {rep_ratios!r}, "
                   "expected 1..20 in order")
    ratios = [r for _rep, r in rep_ratios]
    geomean, lo, hi = _log_stats(ratios)
    return {"rep_ratios": rep_ratios, "ratios": ratios,
            "median": _median(ratios), "geomean": geomean,
            "ci_lo": lo, "ci_hi": hi,
            "clean_series_ok": True}

def _check_results_dir():
    """results/ holds exactly README.md and the two scenario job dirs; a third
    entry (stray file or job dir) fails closed."""
    present = set(os.listdir(RESULTS_DIR))
    expected = {"README.md"} | set(SCENARIOS)
    if present != expected:
        raise Fail(f"{RESULTS_DIR}: entries != committed format "
                   f"(missing={sorted(expected - present)}, "
                   f"extra={sorted(present - expected)})")

def _load_all():
    _check_results_dir()
    return [load_job(s) for s in SCENARIOS]

def load_job(scenario: str):
    jobdir = os.path.join(RESULTS_DIR, scenario)
    if not os.path.isdir(jobdir):
        raise Fail(f"missing scenario job dir: {jobdir}")
    present = set(os.listdir(jobdir))
    expected = job_files(scenario)
    if present != expected:
        raise Fail(f"{jobdir}: file set != committed format "
                   f"(missing={sorted(expected - present)}, "
                   f"extra={sorted(present - expected)})")
    manifest = _parse_manifest(scenario, jobdir)
    _load_loose(scenario, jobdir, manifest)
    _parse_diag_order(scenario, jobdir)
    bins = _parse_bin_sha256(scenario, jobdir)
    machine = _parse_machine(scenario, jobdir)
    marker_symbol = _parse_marker_symbols(scenario, jobdir)
    _validate_aux_packs(scenario, jobdir, manifest)
    cells = {}
    for rep in (1, 2):
        for arm in ARMS:
            cells[f"{arm}{rep}"] = _one_profile(
                scenario, arm, rep, jobdir, f"{scenario}/{arm}/rep{rep}")
    smokes = {arm: _smoke_profile(scenario, arm, jobdir) for arm in ARMS}
    pairs = [(cells[f"sefer{r}"]["total_ir"], cells[f"mi{r}"]["total_ir"])
             for r in (1, 2)]
    ratios = [s / m for s, m in pairs]
    clean = _clean_series(scenario, jobdir, manifest)
    ops = cells["sefer1"]["ops"]
    if any(c["ops"] != ops for c in cells.values()):
        raise Fail(f"{scenario}: root scenario ops disagree across arms/reps")
    return {"scenario": scenario, "dir": jobdir, "bins": bins,
            "machine": machine, "cells": cells, "smokes": smokes,
            "_marker_symbol": marker_symbol,
            "pairs": pairs, "ratios": ratios, "median_ratio": _median(ratios),
            "clean": clean, "ops": ops}

# --- Report / CSV generation ---------------------------------------------------

def _cell_value(job, cell: str) -> int:
    return job["cells"][cell]["total_ir"]

def _self_ir_section(job: str, jobd, out: list):
    scenario = jobd["scenario"]
    out.append(f"### Self-Ir by (object, function) — {scenario} job "
               "(diag build, scale 0.125)")
    out.append("")
    out.append("Every profile's per-(object, function) table sums EXACTLY to that "
               "profile's collected total Ir (asserted). Units: **Ir = instruction "
               "count**, NOT time. Object names below are DISPLAY LABELS derived "
               "from redacted basenames of the original object keys — absolute "
               "machine paths are never rendered; the original object-key identity "
               "was preserved for accounting, so objects and functions are never "
               f"merged. Per P426 design §6, ALL observed (object, function) rows "
               "with self Ir are listed for every cell of both jobs — no top-N "
               "truncation and no aggregate remainder row. Shares per cell are "
               "`self Ir / cell collected total Ir`, with numerator and "
               "denominator shown.")
    out.append("")
    for cell in ("sefer1", "mi1", "sefer2", "mi2"):
        c = jobd["cells"][cell]
        labels = _display_labels(c["table"])
        rows = sorted(c["table"].items(),
                      key=lambda kv: (-kv[1], labels[kv[0][0]], kv[0][1]))
        # ALL observed rows are emitted (P426 design §6): no top-N cut,
        # no aggregate remainder row.
        out.append(f"#### `{scenario}` / `{cell[:-1]}` / rep{cell[-1]} "
                   f"— total {c['total_ir']} Ir")
        out.append("")
        out.append("| (object, function) display label | self Ir | share of "
                   "cell total |")
        out.append("|---|---|---|")
        for (obj, fn), ir in rows:
            out.append(f"| `{labels[obj]}::{fn}` | {ir} | "
                       f"{_pct(ir, c['total_ir'])} |")
        out.append(f"| *(cell total)* | *{c['total_ir']}* | "
                   f"*100.00% ({c['total_ir']} / {c['total_ir']})* |")
        out.append("")

def _judge_frame_section(jobd, out: list):
    scenario = jobd["scenario"]
    out.append(f"### Judge frame vs allocator code — {scenario} job")
    out.append("")
    out.append("The judge frame is the EXACT OBSERVED set of functions "
               "carrying the marker itself plus the judge teardown path "
               "(`Run::free`, `free_all_body`); every OTHER observed "
               "function with self Ir is reported below as allocator/other "
               "observed code — functions NOT observed in a window are "
               "never labeled or inferred, and no fabricated zero entry is "
               "ever emitted for an unobserved function. The frame is "
               "SCAFFOLDING only, NOT attribution: it delimits the judge "
               "harness inside the window so the remainder can be labeled "
               "allocator/other observed code; it assigns no cost to any "
               "component.")
    out.append("")
    # The marker's OBSERVED demangled fn name (e.g.
    # g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval);
    # never labeled from the bare substring alone.
    marker_names = {c["mkey"][1] for c in jobd["cells"].values()}
    if len(marker_names) != 1:
        raise Fail(f"{scenario}: marker fn name differs across cells: "
                   f"{sorted(marker_names)}")
    marker = marker_names.pop()
    A_DEALLOC = "g1_wild_judge::enabled::dispatch::a_dealloc"
    candidate_names = {marker, "<g1_wild_judge::enabled::run::Run>::free",
                       "g1_wild_judge::enabled::scenarios::free_all_body",
                       A_DEALLOC}
    observed = {name for name in candidate_names
                if any(k[1] == name
                       for c in jobd["cells"].values()
                       for k in c["table"])}
    if marker not in observed:
        raise Fail(f"{scenario}: marker function {marker!r} not observed in "
                   "the window tables (fail closed)")
    if "<g1_wild_judge::enabled::run::Run>::free" not in observed:
        raise Fail(f"{scenario}: judge-frame function `Run::free` not "
                   "observed in the window tables (fail closed)")
    if "g1_wild_judge::enabled::scenarios::free_all_body" not in observed:
        if scenario != "grow64":
            raise Fail(f"{scenario}: judge-frame function `free_all_body` "
                       "not observed in the window tables (fail closed)")
        out.append("NOTE: the judge-frame function "
                   "`g1_wild_judge::enabled::scenarios::free_all_body` is NOT "
                   "observed in the grow64 window self-Ir tables; it is "
                   "therefore excluded from the observed frame below (no "
                   "fabricated 0 entry is emitted for it).")
        out.append("")
    if A_DEALLOC not in observed:
        raise Fail(f"{scenario}: judge dispatch wrapper `a_dealloc` not "
                   "observed in the window tables (fail closed)")
    frame_names = observed - {A_DEALLOC}
    def frame_sum(cell):
        return sum(v for k, v in jobd["cells"][cell]["table"].items()
                   if k[1] in frame_names)
    def _cell_of(cell, name):
        key = next((k for k in jobd["cells"][cell]["table"]
                    if k[1] == name), None)
        return 0 if key is None else jobd["cells"][cell]["table"][key]
    out.append("| function (observed) | sefer1 | mi1 | sefer2 | mi2 |")
    out.append("|---|---|---|---|---|")
    for name in sorted(frame_names, key=lambda n: (n != marker, n)):
        out.append("| `" + name + "` | "
                   + " | ".join(str(_cell_of(c, name))
                                for c in ("sefer1", "mi1", "sefer2", "mi2"))
                   + " |")
    out.append("| *judge frame sum (Ir)* "
               "(marker + `Run::free` + `free_all_body` where observed) | "
               + " | ".join(str(frame_sum(c))
                            for c in ("sefer1", "mi1", "sefer2", "mi2"))
               + " |")
    out.append("| *`a_dealloc` self Ir (Ir; judge dispatch wrapper PLUS, for sefer, "
               "the inlined `SeferAlloc::dealloc` body, see NOTE)* | "
               + " | ".join(str(_cell_of(c, A_DEALLOC))
                            for c in ("sefer1", "mi1", "sefer2", "mi2"))
               + " |")
    out.append("| *other observed out-of-line functions sum (Ir)* "
               "(cell total - judge frame sum - `a_dealloc` self Ir) | "
               + " | ".join(str(jobd["cells"][c]["total_ir"]
                                  - frame_sum(c) - _cell_of(c, A_DEALLOC))
                            for c in ("sefer1", "mi1", "sefer2", "mi2"))
               + " |")
    out.append("")
    out.append("NOTE: `" + A_DEALLOC + "` is the judge's dispatch wrapper around "
               "deallocation. It is reported in its own row and is excluded from the "
               "judge frame sum and from the out-of-line residual only for accounting. "
               "Its SELF Ir is NOT judge-only work: `SeferAlloc::dealloc` "
               "(`src/global/sefer_alloc/global_alloc.rs`) is `#[inline(always)]`, so for "
               "the sefer arm the instructions of the inlined allocator free path (and "
               "whatever that body inlines further) are recorded under the symbol "
               "`a_dealloc`. The sefer `a_dealloc` row is therefore judge dispatch PLUS "
               "inlined allocator free work, and this profile does not split the two. "
               "For the mi arm the freeing code is the out-of-line `mi_free` family, "
               "which is listed as its own functions; mi `a_dealloc` is dispatch plus "
               "only what its wrapper inlines. The two `a_dealloc` rows are NOT "
               "like-for-like and no share of the sefer/mi difference is attributed "
               "from them.")
    out.append("")
    obs = {n: {c: _cell_of(c, n) for c in ("sefer1", "mi1", "sefer2", "mi2")}
           for n in sorted(frame_names)}
    equal = all(len(set(v.values())) == 1 for v in obs.values())
    out.append(f"Observed shared-frame equality across arms/reps: "
               f"{'all observed judge-frame values are EQUAL across the four cells' if equal else 'observed judge-frame values DIFFER across cells (exact observed values shown above)'}. "
               "Callgrind repetitions are deterministic: equal values are exact "
               "repeats, NOT independent stochastic sampling.")
    out.append("")

def _job_callgrind_section(jobd, out: list, detailed: bool):
    scenario = jobd["scenario"]
    out.append(f"## Callgrind results — {scenario} job "
               "(one host, one job, never pooled)")
    out.append("")
    for rep in (1, 2):
        for arm in ARMS:
            c = jobd["cells"][f"{arm}{rep}"]
            out.append(
                f"- `{arm}` rep{rep}: total window Ir = **{c['total_ir']} Ir** "
                f"(instructions; marker `{c['mkey'][1]}` explicit calls=1, marker "
                f"self Ir {c['marker_self_ir']} Ir, impl window calls "
                f"{c['impl_calls']}, window_oracle_ok="
                f"{str(c['window_oracle_ok']).lower()}, identity_ok="
                f"{str(c['identity_ok']).lower()}); root scenario ops {c['ops']} "
                "(CONTEXT ONLY: judge TOTAL scenario alloc/free/realloc op count, "
                "NOT a free-window op count, never a normalization denominator)")
    out.append("")
    for rep, (s, m) in enumerate(jobd["pairs"], 1):
        out.append(
            f"- pair rep{rep}: sefer window Ir {s} Ir / mi window Ir {m} Ir = "
            f"{_fmt(s / m)} (UNITLESS; numerator = sefer window Ir, "
            "denominator = mi window Ir)")
    out.append(
        f"- **median of the per-rep paired window-Ir ratios sefer/mi = "
        f"{_fmt(jobd['median_ratio'])}** (UNITLESS, {len(jobd['ratios'])} pairs; "
        "Callgrind is deterministic, so the two reps may coincide — this is NOT "
        "independent stochastic sampling)")
    out.append("")
    if detailed:
        _self_ir_section(scenario, jobd, out)
        _judge_frame_section(jobd, out)
    out.append(f"Smoke profiles (`smoke_callgrind_sefer.out`, `smoke_callgrind_mi.out`) "
               f"pass the same independent `check_window` oracle: "
               + "; ".join(f"{arm} window Ir {jobd['smokes'][arm]['total_ir']} Ir "
                           f"(marker self Ir {jobd['smokes'][arm]['marker_self_ir']} "
                           "Ir, window_oracle_ok="
                           f"{str(jobd['smokes'][arm]['window_oracle_ok']).lower()})"
                           for arm in ARMS) + ".")
    out.append("")

def _clean_section(jobd, out: list, detailed: bool):
    scenario = jobd["scenario"]
    cl = jobd["clean"]
    out.append(f"## Clean paired series — {scenario} job "
               "(20 rotated sefer/mi pairs, scale 1, clean binary only)")
    out.append("")
    out.append("Per-rep paired ratio = **sefer ns_per_op / mi ns_per_op** (UNITLESS; "
               "numerator = sefer ns_per_op in nanoseconds per operation, "
               "denominator = mi ns_per_op in nanoseconds per operation, same rep, "
               "same host, never pooled). "
               f"clean_series_ok={str(cl['clean_series_ok']).lower()}.")
    out.append("")
    if detailed:
        out.append("| rep | sefer ns_per_op ratio (sefer / mi) |")
        out.append("|---|---|")
        for rep, r in cl["rep_ratios"]:
            out.append(f"| {rep} | {_fmt(r)} |")
        out.append("")
    out.append(
        f"- median of the 20 paired ratios = {_fmt(cl['median'])} (UNITLESS)")
    out.append(
        f"- geomean of the 20 paired ratios = {_fmt(cl['geomean'])} (UNITLESS; "
        "exp(mean of log ratios))")
    out.append(
        f"- two-sided 95% Student-t interval over the log ratios (df = 19, critical "
        f"t = {T_CRIT_95_DF19!r}): [{_fmt(cl['ci_lo'])}, {_fmt(cl['ci_hi'])}] "
        "(UNITLESS)")
    out.append("")

def _identity_section(jobs, out: list):
    out.append("## Validation summary (fail-closed booleans)")
    out.append("")
    out.append("| scenario | cell | window_oracle_ok | identity_ok | "
               "find_calls_delta | rescue_delta | cg_impl_calls (window) | "
               "clean_series_ok | smoke window_oracle_ok |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for jobd in jobs:
        scenario = jobd["scenario"]
        cells = sorted(jobd["cells"])
        for i, cell in enumerate(cells):
            c = jobd["cells"][cell]
            out.append(
                f"| {scenario} | {cell[:-1]} rep{cell[-1]} | "
                f"{str(c['window_oracle_ok']).lower()} | "
                f"{str(c['identity_ok']).lower()} | "
                f"{_nul(c['find_calls_delta'])} | {_nul(c['rescue_delta'])} | "
                f"{c['impl_calls']} | "
                f"{str(jobd['clean']['clean_series_ok']).lower()} | "
                + (", ".join(f"{a}: "
                             f"{str(jobd['smokes'][a]['window_oracle_ok']).lower()}"
                             for a in ARMS) if i == 0 else "") + " |")
    out.append("")
    out.append("Legend: `find_calls_delta` = judge-recorded delta of "
               "`slow_find_segment_calls` and `rescue_delta` = judge-recorded delta "
               "of `slow_find_impl_forced_rescue_calls` over the free window "
               "(both JSON null for the mi arm, which has no such counters); "
               "`cg_impl_calls (window)` = Callgrind `calls=` records of "
               "`find_segment_with_free_impl` whose caller is the marker or "
               "reachable from it (an absent record is 0). Identity (P395 "
               "§5.1.1), checked for the sefer cells: `find_calls_delta + "
               "rescue_delta == cg_impl_calls`; for mi cells `cg_impl_calls` must "
               "be 0. Counts, not Ir and not time.")
    out.append("")

def _job_identity_lines(jobd, out: list):
    m = jobd["machine"]
    scenario = jobd["scenario"]
    out.append(f"### Job identity — {scenario}")
    out.append("")
    out.append(f"- slot git HEAD: `{m['git HEAD']}` (EQUAL across both scenario "
               "jobs — the only cross-job equality claimed; binary hashes are "
               "per-scenario builds)")
    out.append(f"- runner host: `{m['runner host']}`")
    out.append(f"- cpu: {m['cpu']} (from machine.txt). OS: machine.txt records NO "
               "OS field; OS is INFERRED from the slot workflow (GitHub Actions "
               "runner; proc/sys capture) as Linux — exact distro/kernel NOT "
               "recorded, and machine.txt never recorded it")
    out.append(f"- rustc: `{m['rustc']}`; valgrind: `{m['valgrind']}`")
    out.append(f"- Cargo.lock SHA-256: `{m['_cargo_lock_sha256']}`")
    out.append(f"- clean binary sha256: `{jobd['bins'][f'target/p426-slot-{scenario}/vj-clean']}` "
               f"(build features per slot source: `{CLEAN_FEATURES}`)")
    out.append(f"- diag binary sha256: `{jobd['bins'][f'target/p426-slot-{scenario}/vj-diag']}` "
               f"(build features per slot source: `{DIAG_FEATURES}`; bin.sha256 "
               "carries ONLY executable hashes — the feature strings come from "
               "the slot source definitions, not from the binaries)")
    out.append(f"- marker symbol (exactly one in the diag binary): "
               f"`{jobd['_marker_symbol']}`")
    out.append(f"- repetitions: 2 per arm (Callgrind, scale 0.125, diag binary) + "
               "20 clean pairs per scenario (scale 1, clean binary). Callgrind "
               "repetitions are deterministic; identical values are exact repeats, "
               "NOT independent stochastic sampling.")
    out.append("")

def generate_block(jobs) -> str:
    out: list = []
    out.append("Generated by `" + GENERATOR_REL + "` (task #408) from `docs/perf/"
               "p426/results/` only; re-verify byte-exactly with `" + CHECK_CMD +
               "`. Stdlib-only, fail-closed: every Callgrind profile passed the "
               "independent `check_window` oracle (marker unique with explicit "
               "calls=1, self-Ir sum == total, marker inclusive == total, real "
               "sanity bound 1e5..1e12), `load_judge` + `check_arm` (13 slow-path "
               "+ 7 flush counters, exact scope, P421 phase_deltas sequence, "
               "sefer same-window identity / mi nulls via `impl_window`), and the "
               "shared clean reducer.")
    out.append("")
    out.append("UNITS: **Ir = instruction count** (Callgrind, instrumented diag "
               "build at scale 0.125 — NEVER time, cycles, cache/TLB), "
               "**ns_per_op = nanoseconds per operation** (clean scale-1 timed "
               "series). All ratios are UNITLESS with the numerator and denominator "
               "named. Ir values and ns_per_op values are NEVER compared as one "
               "metric (different build and scale). No GO/NO-GO threshold is "
               "computed here.")
    out.append("")
    _identity_section(jobs, out)
    growmix = jobs[0]
    grow64 = jobs[1]
    out.append("## Job identities")
    out.append("")
    for jobd in jobs:
        _job_identity_lines(jobd, out)
    _job_callgrind_section(growmix, out, detailed=True)
    _job_callgrind_section(grow64, out, detailed=True)
    _clean_section(growmix, out, detailed=True)
    _clean_section(grow64, out, detailed=True)
    out.append("## Inherited GO/NO-GO bounds (VERBATIM; later candidate only)")
    out.append("")
    out.append("The slot declares NO GO/NO-GO of its own; the following is inherited "
               "VERBATIM (P426 design §8, P425 §10 / P380 §7) and scopes a **LATER "
               "runtime candidate** only — never this Callgrind-only diagnostic "
               "profile:")
    out.append("")
    out.append(VERBATIM_INHERITED_BOUNDS)
    out.append("")
    return "\n".join(out) + "\n"


OS_PROVENANCE = ("Linux (inferred from workflow/proc/sys capture; exact "
                 "distro/kernel not recorded)")

def csv_rows(jobs):
    header = [
        "scenario", "slot_commit_sha", "runner_host", "cpu",
        "os", "rustc", "valgrind",
        "clean_bin_sha256", "clean_build_features",
        "diag_bin_sha256", "diag_build_features",
        "diag_reps_per_arm", "clean_pairs", "diag_scale",
        "total_ir_sefer_rep1_Ir", "total_ir_mi_rep1_Ir",
        "total_ir_sefer_rep2_Ir", "total_ir_mi_rep2_Ir",
        "find_calls_delta_sefer_rep1", "rescue_delta_sefer_rep1",
        "cg_impl_calls_sefer_rep1",
        "find_calls_delta_sefer_rep2", "rescue_delta_sefer_rep2",
        "cg_impl_calls_sefer_rep2",
        "median_ir_ratio_sefer_over_mi_unitless",
        "clean_median_ratio_sefer_over_mi_unitless",
        "clean_geomean_ratio_sefer_over_mi_unitless",
        "clean_ci95_lo_unitless", "clean_ci95_hi_unitless",
        "clean_df", "clean_t_crit_95",
        "marker_window_oracle_ok", "judge_identity_ok", "clean_series_ok",
        "units_note",
    ]
    rows = []
    for jobd in jobs:
        m, c = jobd["machine"], jobd["clean"]
        rows.append([
            jobd["scenario"], m["git HEAD"], m["runner host"], m["cpu"],
            OS_PROVENANCE, m["rustc"], m["valgrind"],
            jobd["bins"][f"target/p426-slot-{jobd['scenario']}/vj-clean"],
            CLEAN_FEATURES,
            jobd["bins"][f"target/p426-slot-{jobd['scenario']}/vj-diag"],
            DIAG_FEATURES,
            "2", "20", DIAG_SCALE,
            str(_cell_value(jobd, "sefer1")), str(_cell_value(jobd, "mi1")),
            str(_cell_value(jobd, "sefer2")), str(_cell_value(jobd, "mi2")),
            _nul(jobd["cells"]["sefer1"]["find_calls_delta"]),
            _nul(jobd["cells"]["sefer1"]["rescue_delta"]),
            str(jobd["cells"]["sefer1"]["impl_calls"]),
            _nul(jobd["cells"]["sefer2"]["find_calls_delta"]),
            _nul(jobd["cells"]["sefer2"]["rescue_delta"]),
            str(jobd["cells"]["sefer2"]["impl_calls"]),
            _fmt(jobd["median_ratio"]),
            _fmt(c["median"]), _fmt(c["geomean"]),
            _fmt(c["ci_lo"]), _fmt(c["ci_hi"]),
            str(DF), repr(T_CRIT_95_DF19),
            "true", "true", str(c["clean_series_ok"]).lower(),
            "Ir=instruction count (diag, scale 0.125); ns_per_op=nanoseconds/op "
            "(clean, scale 1); ratios unitless (sefer numerator / mi denominator); "
            "never pooled",
        ])
    return header, rows

# --- CLI: write / check-report -------------------------------------------------

def _render_block(jobs) -> str:
    return BEGIN_MARK + "\n" + generate_block(jobs) + END_MARK + "\n"

def cmd_write() -> int:
    jobs = _load_all()
    block = _render_block(jobs)
    if os.path.isfile(REPORT_PATH):
        text = _read_text(REPORT_PATH)
        bi = text.find(BEGIN_MARK)
        ei = text.find(END_MARK)
        if bi == -1 or ei == -1 or ei < bi:
            raise Fail(f"{REPORT_PATH}: generated markers missing or "
                       "misordered; refusing to write")
        text = text[:bi] + block + text[ei + len(END_MARK):].lstrip("\n")
        if not text.endswith("\n"):
            text += "\n"
    else:
        text = block
    with open(REPORT_PATH, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    header, rows = csv_rows(jobs)
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"OK: wrote generated block into {REPORT_PATH} and CSV "
          f"{CSV_PATH} ({len(jobs)} job dirs validated)")
    return 0

def _read_exact(path: str) -> str:
    """Report text with NO newline translation (CRLF stays visible)."""
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8", errors="strict")

def cmd_check_report(report_arg: str) -> int:
    report = os.path.abspath(report_arg)
    jobs = _load_all()
    block = _render_block(jobs)
    if not os.path.isfile(report):
        raise Fail(f"{report}: report file not found; run "
                   f"`python -B -I {GENERATOR_REL}` first (default --write)")
    text = _read_exact(report)
    bi = text.find(BEGIN_MARK)
    ei = text.find(END_MARK)
    if bi == -1 or ei == -1 or ei < bi:
        raise Fail(f"{report}: generated markers not found")
    if text.count(BEGIN_MARK) != 1 or text.count(END_MARK) != 1:
        raise Fail(f"{report}: generated markers must each appear exactly once")
    end = ei + len(END_MARK)
    # _render_block ends with END_MARK + "\n"; compare the report bytes as they are
    found = text[bi:end] + text[end:end + 1]
    if found != block:
        raise Fail(f"{report}: generated block does NOT match byte-exactly "
                   "(report is stale or hand-edited)")
    print(f"OK: {report} generated block matches byte-exactly")
    return 0

def main(argv) -> int:
    ap = argparse.ArgumentParser(
        description="P426 committed-reproducibility results digest (stdlib "
                    "only; run with `python -B -I`).")
    ap.add_argument("--check-report", metavar="REPORT.md", default=None,
                    help="byte-check the generated block in REPORT.md "
                         "without writing anything")
    args = ap.parse_args(argv)
    try:
        if args.check_report:
            return cmd_check_report(args.check_report)
        return cmd_write()
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
