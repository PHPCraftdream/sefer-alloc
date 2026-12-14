#!/usr/bin/env python3
"""P428 symmetric free-order-fold window committed-results digest (task #431).
Stdlib only; run ONLY as `python -B -I docs/perf/p428/p428_results_digest.py`.

Reads ONLY `docs/perf/p428/results/` (two committed job dirs `growmix` and `grow64`, each with a compact text `manifest.sha256`, verbatim originals INCLUDING the two gzip JSONL pack containers as untagged manifest entries, and pack member records tagged `packaged in {s}_win.jsonl.gz` / `{s}_clean.jsonl.gz`) plus the committed P427 archive `docs/perf/p427/results/` (cross-protocol comparison only). It NEVER reads any supplied offline log, derived/analysis output, or machine path, and never pools the two jobs. ALL P428 decision statistics come from the sibling reducer `p428_slot_tools.run_reduce(scenario, tempdir)` — imported, never copied — executed on a private `tempfile.TemporaryDirectory` into which only the required records/profiles/provenance are extracted. The preregistered decision language is emitted by the imported `_print_decision_p428`; NO threshold is added here. P427 figures come from `p427_slot_tools.run_reduce` (also imported) fed from the committed P427 packs. Every number in the generated block and the summary CSV originates in one of those two reducer result structures or the raw records they return.

Additional archive validation HERE (reducers validate only record content once extracted): manifest integrity (every `manifest.sha256` line's sha256 AND byte size vs the actual bytes — verbatim files and decoded pack entries), exact verbatim file set, exact pack entry sets/counts (160 win = 2 series x 20 reps x 4 labels / 40 clean per scenario), gzip validity, exactly the two scenario dirs, the slot clean_order/diag_order journals, smoke-record schema via the imported reducer's `load_win_record` (reps 1001), and `bin.sha256` binary identity (two DISTINCT 64-hex hashes over the target-clean/target-diag binaries; binaries NOT archived). Units: window_split ns fields = nanoseconds; clean ns_per_op = ns per operation; Callgrind Ir = instruction count (NEVER time); peak_rss = BYTES, RSS deltas = MiB.

Modes: (default) regenerate the byte-exact generated Markdown block between the BEGIN/END markers in docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md IF that report file already exists (the narrative report is prepared by a separate step; nothing is created), and write docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv; the block is also printed to stdout. --check-report P byte-compares the generated block against the block in P (no file written). --print prints the block only, writing nothing. --selftest runs the imported reducers' selftests, then exits.

No `__pycache__` is produced (`-B`); no output contains a machine path.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import gzip
import hashlib
import io
import os
import statistics
import sys
import tempfile
from contextlib import redirect_stdout

_HERE = os.path.dirname(os.path.abspath(__file__))
_PERF = os.path.dirname(_HERE)
sys.path.insert(0, _HERE)                                   # p428_slot_tools
sys.path.insert(0, os.path.join(_PERF, "p426"))             # transitive deps
sys.path.insert(0, os.path.join(_PERF, "p427"))             # p427 reducer

from p428_slot_tools import (  # noqa: E402
    BOUND,
    CG_LABELS,
    CLEAN_ARMS,
    LABEL_BASE,
    REPS,
    SERIES,
    Fail,
    SPLIT_KEYS,
    WIN_FIELDS,
    _print_decision_p428,
    _print_family,
    load_win_record,
    paired_stats,
    run_reduce,
    strict_json_loads,
    tcrit_975,
)
import p428_slot_tools as p428_tools  # noqa: E402
import p427_slot_tools as p427_tools  # noqa: E402
from p427_slot_tools import DF, _print_decision as p427_print_decision  # noqa: E402

RESULTS_DIR = os.path.join(_HERE, "results")
P427_RESULTS_DIR = os.path.join(_PERF, "p427", "results")
REPORT_PATH = os.path.abspath(os.path.join(
    _PERF, "P428_SYMMETRIC_WINDOW_RESULTS.md"))
CSV_PATH = os.path.abspath(os.path.join(
    _HERE, "..", "P428_SYMMETRIC_WINDOW_RESULTS_summary.csv"))
GENERATOR_REL = "docs/perf/p428/p428_results_digest.py"
REPORT_REL = "docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md"
CSV_REL = "docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv"
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"
SCENARIOS = ("growmix", "grow64")
P427_SCENARIOS = ("growmix", "grow64")
CG_REPS = (1, 2)
SMOKE_REP = 1001                     # slot smoke `inject --rep 1001`
DIAG_ORDER_LINE = "diag build: WJ_PHASE_DIAG=1 bench-internals; fold 0=F0, 1=F1"
OS_LABEL = ("Linux inferred from the p428 slot workflow (GitHub Actions "
            "ubuntu runner); exact distro/kernel not recorded; no host "
            "identity claim")
W32_PACK = "{s}_rec_win.jsonl.gz"    # container FILE name on disk
W32_TAG = "{s}_win.jsonl.gz"         # packaging tag inside the manifest
WCL_PACK = "{s}_rec_clean.jsonl.gz"
WCL_TAG = "{s}_clean.jsonl.gz"
PACKS = ((W32_PACK, W32_TAG), (WCL_PACK, WCL_TAG))
MANIFEST_NAME = "manifest.sha256"
MAX_MANIFEST_LINES = 400

BEGIN_MARK = ("<!-- BEGIN GENERATED P428 RESULTS (docs/perf/p428/"
              "p428_results_digest.py, verbatim) -->")
END_MARK = "<!-- END GENERATED P428 RESULTS -->"

# Slot-definition build features (docs/perf/p428/p428_slot.yml) — SLOT
# DEFINITIONS, not measured values; binaries are identified by bin.sha256.
CLEAN_FEATURES = ("clean build: features `production,internals` via "
                  "CARGO_TARGET_DIR=target-clean, WJ_PHASE_DIAG explicitly "
                  "unset at build time")
DIAG_FEATURES = ("diag build: features `production,internals,bench-internals,"
                 "alloc-decommit` via CARGO_TARGET_DIR=target-diag, "
                 "WJ_PHASE_DIAG=1 at build time")

def fail(msg: str) -> None:
    raise Fail("p428_results_digest: " + msg)

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()

def read_text(path: str) -> str:
    return read_bytes(path).decode("utf-8")

def cap(fn, *args) -> str:
    """Capture stdout of an imported reducer printer (no paths printed)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        fn(*args)
    return buf.getvalue()

# --- archive validation (manifest, packs, binary identity, journals) -------

def load_manifest(scendir: str, scen: str) -> dict:
    # '#' comment header lines carry scenario/run/slot_commit and a base head
    # (P428: `base_main`; P427: `base_pr514_head`); one data line per original:
    # `<sha256>  <bytes>  <source>` and, for pack contents,
    # `  (packaged in <pack>)`. The two gzip pack CONTAINERS are ALSO listed as
    # untagged (verbatim) entries; this digest validates each container's
    # on-disk bytes against its own manifest entry.
    mpath = os.path.join(scendir, MANIFEST_NAME)
    lines = read_text(mpath).splitlines()
    if not lines or len(lines) > MAX_MANIFEST_LINES:
        fail(f"{scen}: {MANIFEST_NAME} has {len(lines)} lines "
             f"(1..{MAX_MANIFEST_LINES} expected)")
    man = {"scenario": scen, "files": [], "run": None,
           "slot_commit": None, "base_main": None, "base_pr514_head": None}
    for ln in lines:
        if ln.startswith("#"):
            parts = ln[1:].strip().split(":", 1)
            if len(parts) == 2 and parts[0] in ("run", "slot_commit",
                                                "base_main",
                                                "base_pr514_head"):
                man[parts[0]] = parts[1].strip()
            continue
        if not ln.strip():
            fail(f"{scen}: {MANIFEST_NAME} contains a blank line")
        parts = ln.split()
        if len(parts) not in (3, 6) or len(parts[0]) != 64 or \
                any(c not in "0123456789abcdef" for c in parts[0]) or \
                not parts[1].isdigit():
            fail(f"{scen}: {MANIFEST_NAME} malformed line: {ln!r}")
        e = {"sha256": parts[0], "bytes": int(parts[1]), "source": parts[2]}
        if len(parts) == 6:
            if parts[3] != "(packaged" or parts[4] != "in" or \
                    not parts[5].endswith(")"):
                fail(f"{scen}: {MANIFEST_NAME} malformed packaging tag: {ln!r}")
            e["storage"] = parts[5][:-1]
        else:
            e["storage"] = "verbatim"
        if os.path.basename(e["source"]) != e["source"]:
            fail(f"{scen}: manifest source must be a plain basename: {e['source']!r}")
        man["files"].append(e)
    if not man["files"]:
        fail(f"{scen}: {MANIFEST_NAME} lists no files")
    base_key = "base_main" if man["base_main"] else "base_pr514_head"
    man["base_key"] = base_key
    if not man[base_key]:
        fail(f"{scen}: {MANIFEST_NAME} header missing base_main or base_pr514_head")
    if len(man["slot_commit"]) != 40 or \
            any(c not in "0123456789abcdef" for c in man["slot_commit"]):
        fail(f"{scen}: manifest slot_commit must be a 40-hex commit hash")
    if len(man[base_key]) != 40 or \
            any(c not in "0123456789abcdef" for c in man[base_key]):
        fail(f"{scen}: manifest {base_key} must be a 40-hex commit hash")
    return man

def expected_verbatim(scen: str) -> set[str]:
    want = {"machine.txt", "bin.sha256", "f0_win_order.txt", "f1_win_order.txt",
            "clean_order.txt", "callgrind_order.txt", "diag_order.txt",
            "smoke_f0_sefer_off.json", "smoke_f0_mi.json"}
    want |= {f"judge_{scen}_{l}_rep{r}.json" for l in CG_LABELS for r in CG_REPS}
    want |= {f"callgrind_{scen}_{l}_rep{r}.out" for l in CG_LABELS for r in CG_REPS}
    want |= {p[0].format(s=scen) for p in PACKS}
    return want

def validate_manifest_and_files(scendir: str, scen: str, man: dict) -> None:
    # Every manifest line's sha256 AND byte size must match the actual bytes:
    # verbatim originals AND the two pack containers as stored on disk, and
    # decoded pack entries against their tagged manifest records; the manifest
    # covers the directory exactly (only manifest.sha256 is furniture).
    entries = man["files"]
    by_source, storages = {}, {}
    for e in entries:
        src = e["source"]
        if src in by_source:
            fail(f"{scen}: manifest source duplicated: {src!r}")
        by_source[src] = e
        storages.setdefault(e["storage"], []).append(src)

    want_verbatim = expected_verbatim(scen)
    got_verbatim = set(storages.get("verbatim", []))
    if got_verbatim != want_verbatim:
        fail(f"{scen}: verbatim manifest set mismatch; missing="
             f"{sorted(want_verbatim - got_verbatim)} "
             f"extra={sorted(got_verbatim - want_verbatim)}")
    for src in sorted(got_verbatim):
        raw = read_bytes(os.path.join(scendir, src))
        e = by_source[src]
        if sha256_bytes(raw) != e["sha256"] or len(raw) != e["bytes"]:
            fail(f"{scen}: verbatim {src} does not match manifest sha256/bytes")

    want_packs = {tag.format(s=scen) for _f, tag in PACKS}
    got_packs = set(storages.keys()) - {"verbatim"}
    if got_packs != want_packs:
        fail(f"{scen}: pack storage names mismatch: "
             f"missing={sorted(want_packs - got_packs)} "
             f"extra={sorted(got_packs - want_packs)}")

    for name in sorted(os.listdir(scendir)):
        if name == MANIFEST_NAME:
            continue
        if name.endswith(".sha256") and name != "bin.sha256":
            fail(f"{scen}: stray sidecar {name}")
        if name not in got_verbatim:
            fail(f"{scen}: file {name} present in job dir but not in manifest")

def expected_pack_names(scen: str) -> dict[str, set[str]]:
    win, clean = set(), set()
    for s in SERIES:
        for r in range(1, REPS + 1):
            for b in LABEL_BASE:
                win.add(f"rec_win_{scen}_{s}_{b}_rep{r}.json")
    for r in range(1, REPS + 1):
        for a in CLEAN_ARMS:
            clean.add(f"rec_clean_{scen}_{a}_rep{r}.json")
    return {W32_TAG.format(s=scen): win, WCL_TAG.format(s=scen): clean}

def load_pack(scendir: str, scen: str, pack_file: str) -> list[dict]:
    """Gzip-decode a JSONL pack (stream validity); verify entry hashes."""
    path = os.path.join(scendir, pack_file)
    try:
        with gzip.open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        fail(f"{scen}/{pack_file}: gzip stream invalid: {exc}")
    entries = []
    for i, line in enumerate(data.decode("utf-8").splitlines(), 1):
        if not line.strip():
            fail(f"{scen}/{pack_file}: blank line {i}")
        e = strict_json_loads(line, f"{pack_file}#{i}")
        for key in ("source", "sha256", "content_b64"):
            if key not in e:
                fail(f"{scen}/{pack_file}#{i}: pack entry missing {key!r}")
        try:
            raw = base64.b64decode(e["content_b64"], validate=True)
        except (binascii.Error, ValueError) as exc:
            fail(f"{scen}/{pack_file}#{i}: content_b64 invalid: {exc}")
        if sha256_bytes(raw) != e["sha256"]:
            fail(f"{scen}/{pack_file}#{i} ({e['source']}): sha256 mismatch")
        if os.path.basename(e["source"]) != e["source"]:
            fail(f"{scen}/{pack_file}#{i}: source must be a plain basename")
        entries.append({"source": e["source"], "sha256": e["sha256"], "bytes": raw})
    return entries

def validate_packs(scendir: str, scen: str, man: dict) -> dict[str, dict]:
    """Exact entry sets/counts; manifest coverage with same sha/bytes."""
    want = expected_pack_names(scen)
    got = {}
    for pack_file, tag in PACKS:
        entries = load_pack(scendir, scen, pack_file.format(s=scen))
        names = [e["source"] for e in entries]
        tag_s = tag.format(s=scen)
        if len(set(names)) != len(names):
            fail(f"{scen}/{pack_file}: duplicate entry sources")
        got[tag_s] = {e["source"]: e for e in entries}
        if set(names) != want[tag_s]:
            fail(f"{scen}/{pack_file}: entry set mismatch; missing="
                 f"{sorted(want[tag_s] - set(names))[:6]} "
                 f"extra={sorted(set(names) - want[tag_s])[:6]}")
    counts = {W32_TAG.format(s=scen): 160, WCL_TAG.format(s=scen): 40}
    for pack, n in counts.items():
        if len(got[pack]) != n:
            fail(f"{scen}/{pack}: expected {n} entries, got {len(got[pack])}")
    for e in man["files"]:
        store = e["storage"]
        if store in got:
            ent = got[store].get(e["source"])
            if ent is None or ent["sha256"] != e["sha256"] or \
                    len(ent["bytes"]) != e["bytes"]:
                fail(f"{scen}: manifest entry {e['source']} not covered by "
                     f"{store} with the same sha256/bytes")
    for pack in got:
        n_in_manifest = sum(1 for e in man["files"]
                            if e["storage"] == pack and e["source"] in got[pack])
        if n_in_manifest != len(got[pack]):
            fail(f"{scen}/{pack}: manifest covers {n_in_manifest} of "
                 f"{len(got[pack])} entries")
    return got

def validate_binaries(scendir: str, scen: str) -> list[dict]:
    # Binaries NOT archived; identity ONLY via bin.sha256: exactly two
    # '<64-hex> <path>' lines over the target-clean/target-diag binaries,
    # two DISTINCT hashes within this job.
    lines = [l.strip() for l in read_text(os.path.join(scendir, "bin.sha256"))
             .splitlines() if l.strip()]
    if len(lines) != 2 or any(len(l.split()) != 2 for l in lines):
        fail(f"{scen}: bin.sha256 must be exactly two '<64-hex> <path>' lines")
    out, hashes = [], []
    for l in lines:
        h, path = l.split()
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            fail(f"{scen}: bin.sha256 hash for {path!r} is not 64-hex")
        want = ("target-clean" if "target-clean" in path
                else "target-diag" if "target-diag" in path else None)
        if want is None or not path.endswith("release/examples/g1_wild_judge"):
            fail(f"{scen}: bin.sha256 path {path!r} is not the expected "
                 f"target-clean/target-diag g1_wild_judge binary")
        out.append({"kind": want, "sha256": h})
        hashes.append(h)
    if out[0]["kind"] == out[1]["kind"]:
        fail(f"{scen}: bin.sha256 must cover ONE target-clean and ONE "
             f"target-diag binary, got {sorted(o['kind'] for o in out)}")
    if len(set(hashes)) != 2:
        fail(f"{scen}: bin.sha256 hashes must be two DISTINCT binaries")
    return out

def validate_journals(scendir: str, scen: str) -> None:
    # Slot journals beyond the reducer's own rotation validation (the reducer
    # validates f0/f1_win_order and callgrind_order fail-closed inside
    # run_reduce): clean rotation rep odd `sefer mi` / even `mi sefer`, and
    # diag_order.txt = the slot's exact printf line.
    rows = []
    for line in read_text(os.path.join(scendir, "clean_order.txt")).splitlines():
        if line.strip():
            rows.append(line.split())
    if len(rows) != REPS:
        fail(f"{scen}: clean_order.txt must have {REPS} rep lines, got {len(rows)}")
    for rep, parts in enumerate(rows, 1):
        want = ["sefer", "mi"] if rep % 2 == 1 else ["mi", "sefer"]
        if len(parts) != 3 or parts[0] != str(rep) or parts[1:] != want:
            fail(f"{scen}: clean_order.txt rep{rep} = {parts!r} != expected "
                 f"'{rep} {' '.join(want)}'")
    if read_text(os.path.join(scendir, "diag_order.txt")).strip() != DIAG_ORDER_LINE:
        fail(f"{scen}: diag_order.txt does not match the slot's exact line")

def validate_smoke(scendir: str, scen: str) -> None:
    # Smoke records are guards, not a series: schema-validated via the IMPORTED
    # load_win_record (rep 1001); no statistics from them.
    for label in ("f0_sefer_off", "f0_mi"):
        name = f"smoke_{label}.json"
        path = os.path.join(scendir, name)
        rec, _fa, _fold, _seed = load_win_record(path, scen, label, SMOKE_REP)
        if rec["rep"] != SMOKE_REP or rec["scenario"] != scen:
            fail(f"{scen}/{name}: smoke rep/scenario mismatch")

def place_and_reduce(scendir: str, scen: str, packs: dict) -> dict:
    """Extract ONLY what run_reduce needs into a private temp dir, then run
    the IMPORTED P428 reducer on it (nothing copied)."""
    needed: dict[str, bytes] = {}
    for pack in packs.values():
        for name, ent in pack.items():
            needed[name] = ent["bytes"]
    for name in ([f"judge_{scen}_{l}_rep{r}.json" for l in CG_LABELS for r in CG_REPS]
                 + [f"callgrind_{scen}_{l}_rep{r}.out" for l in CG_LABELS
                    for r in CG_REPS]
                 + ["machine.txt", "bin.sha256", "f0_win_order.txt",
                    "f1_win_order.txt", "callgrind_order.txt", "diag_order.txt"]):
        needed[name] = read_bytes(os.path.join(scendir, name))
    with tempfile.TemporaryDirectory(prefix="p428_digest_") as tmp:
        for name, raw in needed.items():
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(raw)
        return run_reduce(scen, tmp)   # fail-closed: raises Fail on any defect

P427_VERBATIM_BASE = ("machine.txt", "bin.sha256", "win_order.txt", "diag_order.txt")
P427_PACK_COUNTS = {"win": 80, "clean": 40, "raw": 130, "valgrind": 4}

def validate_p427_archive(scendir: str, scen: str, man: dict) -> None:
    # Integrity-validate the committed P427 archive (same discipline as P428's,
    # adapted to the P427 layout): every manifest entry's sha256 AND byte size
    # vs the actual bytes (verbatim files and pack containers on disk, decoded
    # pack members vs their tagged manifest lines), exact verbatim set, exact
    # member sets/counts, exact directory coverage.
    cg = ("sefer_off", "sefer_on")
    R = range(1, REPS + 1)
    want_verbatim = (set(P427_VERBATIM_BASE)
                     | {f"judge_{scen}_{l}_rep{r}.json" for l in cg for r in CG_REPS}
                     | {f"callgrind_{scen}_{l}_rep{r}.out" for l in cg for r in CG_REPS}
                     | {f"smoke_diag_{l}.json" for l in p427_tools.LABELS}
                     | {f"{scen}_{k}.jsonl.gz"
                        for k in ("rec_win", "rec_clean", "raw", "valgrind")})
    by_source, verbatim, tagged = {}, set(), {}
    for e in man["files"]:
        if e["source"] in by_source:
            fail(f"p427/{scen}: duplicate manifest source {e['source']!r}")
        by_source[e["source"]] = e
        if e["storage"] == "verbatim":
            verbatim.add(e["source"])
        else:
            tagged.setdefault(e["storage"], []).append(e["source"])
    if verbatim != want_verbatim:
        fail(f"p427/{scen}: verbatim manifest set mismatch; missing="
             f"{sorted(want_verbatim - verbatim)} extra={sorted(verbatim - want_verbatim)}")
    for src in sorted(verbatim):
        raw = read_bytes(os.path.join(scendir, src))
        if sha256_bytes(raw) != by_source[src]["sha256"] or \
                len(raw) != by_source[src]["bytes"]:
            fail(f"p427/{scen}: verbatim {src} does not match manifest sha256/bytes")
    packs = {f"{scen}_{stem}.jsonl.gz": kind for stem, kind in
             (("rec_win", "win"), ("rec_clean", "clean"), ("raw", "raw"),
              ("valgrind", "valgrind"))}
    if set(tagged) != set(packs):
        fail(f"p427/{scen}: pack storage tags mismatch: {sorted(tagged)}")
    L = p427_tools.LABELS
    A = p427_tools.CLEAN_ARMS
    want_members = {
        "win": {f"rec_win_{scen}_{l}_rep{r}.json" for l in L for r in R},
        "clean": {f"rec_clean_{scen}_{a}_rep{r}.json" for a in A for r in R},
        "raw": ({f"raw_win_{scen}_{l}_rep{r}.txt" for l in L for r in R}
                | {f"raw_clean_{scen}_{a}_rep{r}.txt" for a in A for r in R}
                | {f"raw_diag_{scen}_{l}_rep{r}.txt" for l in cg
                   for r in CG_REPS}
                | {f"raw_smoke_diag_{l}.txt" for l in L}
                | {f"raw_smoke_clean_{a}.txt" for a in A}),
        "valgrind": {f"valgrind_{scen}_{l}_rep{r}.log" for l in cg
                     for r in CG_REPS},
    }
    for pack, kind in packs.items():
        entries = load_pack(scendir, scen, pack)
        names = {e["source"] for e in entries}
        if names != want_members[kind] or \
                len(entries) != P427_PACK_COUNTS[kind]:
            fail(f"p427/{scen}/{pack}: member set/count mismatch (got "
                 f"{len(entries)}, want {P427_PACK_COUNTS[kind]})")
        tagged_lines = {n: by_source[n] for n in tagged[pack]}
        if set(tagged_lines) != names:
            fail(f"p427/{scen}/{pack}: manifest does not cover exactly the "
                 f"decoded member set")
        for e in entries:
            m = tagged_lines[e["source"]]
            if e["sha256"] != m["sha256"] or len(e["bytes"]) != m["bytes"]:
                fail(f"p427/{scen}/{pack}: member {e['source']} does not match "
                     f"manifest sha256/bytes")
    for name in sorted(os.listdir(scendir)):
        if name != MANIFEST_NAME and name not in verbatim:
            fail(f"p427/{scen}: file {name} present in job dir but not in manifest")

# Preregistration quotation (design §6/§6.0; EXACT wording, included verbatim
# in the GENERATED BLOCK ONLY — the report narrative carries NO manual results
# numbers).
PREREG_QUOTE = [
    "### Preregistration quotation (design §6/§6.0 — EXACT wording, quoted; no results appear here)", "",
    "```",
    "Corrected RSS (new in P428 — the decision-relevant memory check). For every rep: `corrected_ON_rss = peak_rss(sefer_on) − flush_ablation.buffer_bytes` (bytes). **`corrected_ON_rss` must be POSITIVE** — a non-positive value is an underflow/corruption (buffer bytes exceeding the process peak) and FAILS CLOSED before any ratio or division is formed. The trip test compares corrected ON vs OFF:",
    "",
    "    ratio   = max(OFF, corrected_ON) / min(OFF, corrected_ON)   (UNITLESS)",
    "    delta   = |OFF − corrected_ON| / 1048576                     (MiB)",
    "    RISK    iff ratio > 1.10 AND delta > 64 MiB",
    "",
    "(direction-agnostic, both directions covered). A corrected-RSS trip feeds UNKNOWN.",
    "",
    "**EXACT preregistered decision rule (F0 ON/mi ONLY, measured from `window_split.free_only_ns` per §6.0, per scenario, per host):**",
    "",
    "- **lower 95% CI bound > 1.10** — insufficient for window parity — applies ONLY when (a) every oracle in §5 is valid for all records of the series (they are fail-closed, so reaching a verdict at all means valid), (b) the route is UNCHANGED (zero `route_changed` reps in F0), and (c) the corrected RSS did not trip (zero RISK reps). Otherwise the branch below applies.",
    "- **UNKNOWN** — if the CI crosses 1.10, OR any F0 rep's OFF/ON route fields diverge (including an exact batch flush-event-fingerprint difference), OR any F0 rep trips the corrected-RSS dual rule above. Measurements are kept, not discarded.",
    "- **upper 95% CI bound ≤ 1.10** — HEADROOM ONLY — NOT a product win: the diverted blocks are returned post-window; the route's work still exists, only its placement relative to the timer changed.",
    "",
    "All other families carry NO threshold and NO preregistered verdict.",
    "```", "",
    "Design §6.0 amendment — the EXACT two preregistration-amendment bullets, quoted verbatim from `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` (section \"Pre-registration amendment (before any P428 data)\"):\n\n```\n- **ONLY change: the primary decision family (F0 ON/mi) is measured from `window_split.free_only_ns` instead of `free_window_ns`.**\n- The thresholds (1.10 parity reference), the CI construction (paired log-t, two-sided 95%, df = 19), the decision logic (INSUFFICIENT / UNKNOWN / HEADROOM ONLY, route-change and corrected-RSS gating) and the corrected RSS formula (`corrected_ON = peak_rss − buffer_bytes`, dual rule 1.10 / 64 MiB, positivity fail-closed) remain EXACTLY unchanged. No other family, threshold, or oracle is amended.\n```", "",
    "All three F0 ON/mi branches (INSUFFICIENT / UNKNOWN / HEADROOM ONLY) are emitted for the MEASURED data by the imported reducer's _print_decision_p428 in the decision section above; the quotation is the rule text only. Units: peak_rss BYTES, delta MiB = bytes / 1,048,576; ratio UNITLESS; the dual rule is ratio > 1.10 AND delta > 64 MiB.", ""]

def p427_vs_p428_table(res: dict, res27: dict) -> list[str]:
    """Reducer-derived comparison table (NO hand-entered numbers)."""
    f, f27 = res["fam"], res27["fam"]
    st28, st27 = f["f0 ON/mi"], f27["ON/mi"]
    cl28, cl27 = f["clean sefer/mi"], f27["clean sefer/mi"]
    ir28 = statistics.median(
        res["cg"]["sefer_off"][i][0] / res["cg"]["sefer_on"][i][0] for i in range(2))
    ir27 = statistics.median(
        res27["cg"]["sefer_off"][i][0] / res27["cg"]["sefer_on"][i][0] for i in range(2))
    ci = lambda s: f"{s['geomean']:.6f} [{s['ci_lo']:.6f}, {s['ci_hi']:.6f}]"
    rows = [
        ("ON/mi ratio geomean [95% CI]", ci(st28), ci(st27),
         "METRIC/SYMMETRY DIFFER: P428 = paired window_split.free_only_ns under "
         "SYMMETRIC fold; P427 = paired whole-window free_window_ns under "
         "ASYMMETRIC diagnostics"),
        ("clean sefer/mi ns_per_op geomean [95% CI]", ci(cl28), ci(cl27),
         "same metric KIND (clean ns_per_op), DIFFERENT runs/commits; not pooled"),
        ("Callgrind OFF/ON window-Ir median (2 reps)", f"{ir28:.6f}", f"{ir27:.6f}",
         "Ir = instruction count, NEVER time; both diag builds, fold OFF"),
        ("route-changed reps / corrected-RSS risk reps",
         f"{res['route_changed_reps']['f0']}/{REPS} / {res['rss']['f0']['risks']}/{REPS}",
         f"{res27['route_changed_reps']}/{REPS} / {res27['risks']}/{REPS}",
         "P428 counts are F0; P427 counts are its single series"),
    ]
    out = ["### P428-vs-P427 comparison of key families (reducer-derived ONLY; "
           "the two columns come from different protocols — P428: symmetric "
           "free-order fold, decision metric window_split.free_only_ns; P427: "
           "asymmetric free-path diagnostics, whole-window free_window_ns — so "
           "ratio/CI rows are NOT directly comparable and NO cross-protocol "
           "inference is drawn)", "",
           "| key family | P428 (this archive) | P427 (committed archive) | note |",
           "|---|---|---|---|"]
    out += [f"| {m} | {a} | {b} | {n} |" for m, a, b, n in rows]
    out.append("")
    return out

def place_and_reduce_p427(scendir: str, scen: str) -> dict:
    # P427 committed archive -> IMPORTED P427 reducer (comparison only). The
    # P427 archive itself is integrity-validated first (manifest sha256 AND
    # byte size vs actual bytes for verbatim files, the four pack containers,
    # and decoded pack members vs their tagged manifest lines; exact member
    # sets/counts 80 win / 40 clean / 130 raw / 4 valgrind). Nothing from any
    # digest output file or log is used as a source.
    man = load_manifest(scendir, scen)
    validate_p427_archive(scendir, scen, man)

    def pack_of(pack: str) -> dict:
        entries = load_pack(scendir, scen, pack)
        d = {}
        for e in entries:
            if e["source"] in d:
                fail(f"p427/{scen}/{pack}: duplicate entry {e['source']}")
            d[e["source"]] = e["bytes"]
        return d
    needed = {**pack_of(f"{scen}_rec_win.jsonl.gz"),
              **pack_of(f"{scen}_rec_clean.jsonl.gz")}
    cg = ("sefer_off", "sefer_on")
    for name in ([f"judge_{scen}_{l}_rep{r}.json" for l in cg for r in CG_REPS]
                 + [f"callgrind_{scen}_{l}_rep{r}.out" for l in cg for r in CG_REPS]
                 + ["machine.txt", "bin.sha256", "win_order.txt", "diag_order.txt"]):
        needed[name] = read_bytes(os.path.join(scendir, name))
    with tempfile.TemporaryDirectory(prefix="p427_digest_") as tmp:
        for name, raw in needed.items():
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(raw)
        return p427_tools.run_reduce(scen, tmp)

# --- digest-only, non-preregistered descriptive helpers --------------------

def outlier_report(st: dict) -> list[str]:
    # Per-rep ratios outside ±20% of the family median; medians with and
    # without them (descriptive sensitivity only).
    med = st["median"]
    lo, hi = 0.8 * med, 1.2 * med
    out = [(i, r) for i, r in enumerate(st["ratios"], 1) if not (lo <= r <= hi)]
    lines = [f"  reps outside median ±20% of family {st['label']} "
             f"(window [0.8 x {med:.6f}, 1.2 x {med:.6f}] = "
             f"[{lo:.6f}, {hi:.6f}]): "
             + (", ".join(f"rep{i} ratio {r:.6f}" for i, r in out)
                if out else "none")]
    if out:
        keep = [r for i, r in enumerate(st["ratios"], 1) if (i, r) not in out]
        lines.append(f"  median with outliers ({len(st['ratios'])} reps) = "
                     f"{med:.6f}; median without them ({len(keep)} reps) = "
                     f"{statistics.median(keep):.6f} "
                     "(descriptive sensitivity only, NO threshold)")
    else:
        lines.append(f"  median (no reps excluded) = {med:.6f}")
    return lines

def decision_block(res: dict) -> tuple[str, str]:
    # Emitted via the IMPORTED _print_decision_p428 so the preregistered
    # language is byte-identical to the reducer's; returns (text, verdict).
    rss_bad = res["rss"]["f0"]["risks"] > 0
    route_bad = res["route_changed_reps"]["f0"] > 0
    why = (f"F0 corrected RSS: {res['rss']['f0']['risks']}/{REPS} reps trip "
           f"the dual rule; F0 route: "
           f"{res['route_changed_reps']['f0']}/{REPS} reps diverge")
    text = cap(_print_decision_p428, res["fam"]["f0 ON/mi"], rss_bad or route_bad, why)
    verdict = next((l for l in text.splitlines() if l.startswith("  verdict:")), "")
    if not verdict:
        fail(f"{res['scenario']}: reducer emitted no F0 ON/mi verdict line")
    return text, verdict.strip()

def decision_block_p427(res: dict) -> tuple[str, str]:
    rss_bad = res["risks"] > 0
    route_bad = res["route_changed_reps"] > 0
    why = (f"{res['risks']}/{REPS} reps trip the dual RSS rule; "
           f"{res['route_changed_reps']}/{REPS} reps have OFF/ON route divergence")
    text = cap(p427_print_decision, res["fam"]["ON/mi"], rss_bad or route_bad, why)
    verdict = next((l for l in text.splitlines() if l.startswith("  verdict:")), "")
    if not verdict:
        fail(f"p427 {res['scenario']}: no verdict line emitted")
    return text, verdict.strip()

def arm_split_medians(res: dict) -> list[tuple[str, str, float]]:
    """Median of each window_split field per label per series, from the
    reducer-returned raw records."""
    rows: list[tuple[str, str, float]] = []
    fields = [f for f in SPLIT_KEYS
              if not (f == "shuffle_ns" and res["scenario"] != "growmix")]
    for s in SERIES:
        for b in LABEL_BASE:
            for f in fields:
                vals = [res["win"][s][b][r]["window_split"][f]
                        for r in range(1, REPS + 1)]
                nums = [v for v in vals if v is not None]
                if len(nums) != len(vals):
                    fail(f"{res['scenario']} {s}_{b}: null {f} in window_split")
                rows.append((f"{s}_{b}", f, statistics.median(nums)))
    return rows

# --- generated block -------------------------------------------------------

def fmt_pct(num: float, den: float, what: str) -> str:
    return (f"{what} = {100.0 * num / den:.4f}% "
            f"(numerator {num:.6g}, denominator {den:.6g})")

def family_lines(res: dict, key: str, note: str, outliers: bool = True) -> list[str]:
    st = res["fam"][key]
    out = [cap(_print_family, st, note).rstrip()]
    if outliers:
        out += outlier_report(st)
    return out

def window_split_lines(res: dict) -> list[str]:
    scen = res["scenario"]
    out = ["### Window-split descriptive families (amendment fields full_window_ns / sample_ns / free_only_ns"
           + (", shuffle_ns" if scen == "growmix" else "") + "; paired across the same label pairs; NO threshold)", ""]
    for s in SERIES:
        for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF"):
            for fld in WIN_FIELDS:
                out += family_lines(res, f"{s} {fld} {label}",
                                    f"{s} {fld} {label} (descriptive; no threshold)")
        if scen == "growmix":
            for label2 in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF"):
                out += family_lines(res, f"{s} shuffle_ns {label2}",
                                    f"{s} shuffle_ns {label2} (growmix only; "
                                    "null for grow64; descriptive; no threshold)")
    out.append("")
    return out

def job_section(res: dict, man: dict, binaries: list[dict]) -> list[str]:
    scen = res["scenario"]
    out: list[str] = []
    out += [f"## Job {scen} (ONE job, ONE host per job, ONE binary pair — jobs never pooled)", ""]
    out += [f"- archive run id: {man['run']}; slot commit: {man['slot_commit']}; "
            f"base head ({man['base_key']}): {man[man['base_key']]}",
            f"- OS: {OS_LABEL}",
            f"- nproc (machine.txt, archived verbatim): "
            f"{res['machine'].splitlines()[-1].strip()}",
            f"- binary features (SLOT DEFINITIONS from docs/perf/p428/"
            f"p428_slot.yml, not measured): {CLEAN_FEATURES}; {DIAG_FEATURES}"]
    for b in binaries:
        out.append(f"- binary sha256 ({b['kind']}): {b['sha256']}")
    out += ["- repeats: 20 reps x 2 series (F0 fold OFF, F1 fold ON) x 4 labels; "
            "20 clean sefer/mi pairs; 2 Callgrind reps per label (scale 0.125); "
            "2 smoke guard records (reps 1001)",
            f"- window_split maximum observed signed (sum - full) across all "
            f"{2 * len(LABEL_BASE) * REPS} diagnostic records = "
            f"{res['split_max_diff_ns']} ns (reducer tolerance 100000 ns)",
            ""]

    out += ["### Digest status booleans", ""]
    dtext, verdict = decision_block(res)
    route_bad = res["route_changed_reps"]["f0"] > 0
    rss_bad = res["rss"]["f0"]["risks"] > 0
    wl_ok = all(res["win"]["f0"][b][r]["ops"] == res["win"]["f1"][b][r]["ops"]
                for b in LABEL_BASE for r in range(1, REPS + 1))
    out += [f"- workload_equal_ok: {str(wl_ok).lower()} (checksum, seed and ops equal across the 4 labels of every rep in BOTH series AND identical across F0/F1 per rep — FAIL-CLOSED inside run_reduce; the ops equality is recomputed here from the returned records as a cross-check, not asserted)",
            f"- route_ok (F0): {str(not route_bad).lower()} ({res['route_changed_reps']['f0']}/{REPS} reps with OFF/ON route divergence; reported, never rejected)",
            f"- rss_rule_tripped (F0 corrected): {str(rss_bad).lower()} ({res['rss']['f0']['risks']}/{REPS} reps trip the dual rule)",
            f"- window_oracle_ok: true (the imported reducer re-validated the P426 window oracle per Callgrind cell FAIL-CLOSED inside run_reduce, so a returned cg structure proves it)", ""]

    out += ["### Preregistered decision (F0 ON/mi window_split.free_only_ns, emitted by the imported reducer _print_decision_p428 — verbatim, no new thresholds)", "", "```", dtext.rstrip(), "```", "",
            f"Self-check: the verdict line above is byte-identical to the imported `p428_slot_tools._print_decision_p428` output for THIS job's data (captured via contextlib.redirect_stdout); quotable rule reference {BOUND} with df={DF}, tcrit(0.975,{DF})={tcrit_975(DF):.6f}.", ""]

    out += PREREG_QUOTE

    out += ["### F0/F1 window families (marker-body ns; paired ratios UNITLESS; imported reducer statistics, verbatim printing; NO threshold except the F0 ON/mi decision above)", ""]
    notes = {"ON/mi": "sefer_on / mi (decision metric = free_only_ns for F0, "
                      "full window otherwise; no threshold outside F0 ON/mi)",
             "OFF/mi": "sefer_off / mi window ns (real route vs mi; no threshold)",
             "OFF_control/OFF": "repeatability control, CI SHOULD cover 1.0; no threshold",
             "ON/OFF": "diverted vs real route (no threshold)"}
    for s in SERIES:
        for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF"):
            key = f"{s} {label}"
            out += family_lines(res, key, f"{key}: {notes[label]}")
            if label == "ON/OFF":
                st = res["fam"][key]
                out.append("  " + fmt_pct(1.0 - st["geomean"], 1.0,
                           f"descriptive in-window flush share of {key} "
                           "(1 - ON/OFF geomean); a window-TIME share, NOT an "
                           "eliminated-work claim"))
            out.append("")

    out += window_split_lines(res)

    out += ["### Per-arm window-split medians (ns; median over the 20 reps per label, computed from the reducer-returned raw records; descriptive, NO threshold)", ""]
    for arm, fld, med in arm_split_medians(res):
        out.append(f"- {arm} {fld}: median {med:.1f} ns")
    out.append("")

    out += ["### F1/F0 paired equivalent-work costs (same seed per rep; "
            "descriptive, NO threshold)", ""]
    out += family_lines(res, "F1/F0 replay sefer_on",
                        "F1/F0 paired replay_ns, armed sefer_on only")
    for b in LABEL_BASE:
        out += family_lines(res, f"F1/F0 {b}",
                            f"F1/F0 paired free_window_ns, {b} (same seed per rep)")
    out.append("")

    out += ["### Raw per-rep replay_ns (armed sefer_on only; ns, taken after the timer, outside the decision; sourced directly from the reducer-returned raw records res['win'][series]['sefer_on'][rep]['replay_ns']; descriptive, NO threshold)", ""]
    for s in SERIES:
        vals = [res["win"][s]["sefer_on"][r]["replay_ns"] for r in range(1, REPS + 1)]
        if any(v is None for v in vals):
            fail(f"{scen} {s}: null replay_ns in an armed sefer_on record")
        out.append(f"- {s} sefer_on replay_ns ({REPS} reps, ns): ["
                   + ", ".join(map(str, vals)) + "]")
    out.append("")

    out += ["### Callgrind OFF/ON (diag build, scale 0.125, fold OFF; Ir = "
            "instruction count, NEVER time; INFORMATIONAL only)", ""]
    ratios = []
    for rep in CG_REPS:
        off_ir = res["cg"]["sefer_off"][rep - 1][0]
        on_ir = res["cg"]["sefer_on"][rep - 1][0]
        ratios.append(off_ir / on_ir)
        out.append(f"- cg rep{rep}: OFF {off_ir} Ir / ON {on_ir} Ir = "
                   f"{off_ir / on_ir:.6f} (UNITLESS Ir/Ir, NOT time)")
    out.append(f"- median OFF/ON window-Ir ratio = "
               f"{statistics.median(ratios):.6f} (2 deterministic-capable reps; "
               "INFORMATIONAL only)")
    out += ["", "### Corrected RSS (peak_rss BYTES, deltas MiB; corrected_ON = raw ON peak_rss - flush_ablation.buffer_bytes, must be POSITIVE; RISK iff max/min > 1.10 AND |OFF - corrected| > 64 MiB, direction-agnostic; F0 feeds the decision, F1 descriptive)", ""]
    for s in SERIES:
        rr = res["rss"][s]
        kind = "decision-relevant (corrected)" if s == "f0" else "descriptive"
        out.append(f"- {s} ({kind}):")
        for rep in range(1, REPS + 1):
            off_rss, on_rss = rr["raw_off"][rep - 1], rr["raw_on"][rep - 1]
            corr = rr["corrected_on"][rep - 1]
            flag = ("RISK" if (rr["ratios"][rep - 1] > 1.10
                              and rr["deltas"][rep - 1] > 64.0) else "ok")
            out.append(f"  rep{rep}: OFF {off_rss} bytes, raw ON {on_rss} bytes, "
                       f"corrected ON {corr} bytes; corrected max/min = "
                       f"{rr['ratios'][rep - 1]:.6f}, |OFF-ON corrected| = "
                       f"{rr['deltas'][rep - 1]:.1f} MiB -> {flag} "
                       f"(direction {rr['dirs'][rep - 1]})")
        out.append(f"  {s}: reps tripping BOTH corrected-rule halves = "
                   f"{rr['risks']}/{REPS}")
    out += ["", "### Route-change accounting (F0+F1; per rep; reported, never rejected)", ""]
    for s in SERIES:
        for rep in range(1, REPS + 1):
            diffs = res["route_changed"][(s, rep)]
            out.append(f"- {s} rep{rep}: " + ("routes changed: " + "; ".join(diffs)
                                              if diffs else "route unchanged"))
    out += ["", "### Clean full-scenario comparator (ns_per_op = ns per operation; judged SEPARATELY by the owner; NO threshold)", ""]
    out += family_lines(res, "clean sefer/mi",
                        "clean sefer / mi full-scenario ns_per_op")
    out.append("")
    return out

def p427_section(res27: dict, man27: dict, res: dict) -> list[str]:
    out = [f"### P427 reference job {res27['scenario']} (archive run {man27['run']}, slot commit {man27['slot_commit']})", "",
           f"- archive run id: {man27['run']}; slot commit: {man27['slot_commit']}; base head ({man27['base_key']}): {man27[man27['base_key']]}", ""]
    dtext, verdict = decision_block_p427(res27)
    out += ["### P427 preregistered decision (ON/mi whole-window free_window_ns, emitted by the imported reducer _print_decision — verbatim; measured under ASYMMETRIC diagnostics, verdict NOT confirmed as robust)", "", "```", dtext.rstrip(), "```", ""]
    out += family_lines(res27, "ON/mi",
                        "sefer_on / mi whole-window ns (P427 metric; asymmetric diagnostics)")
    out += family_lines(res27, "clean sefer/mi",
                        "P427 clean sefer / mi ns_per_op (no diagnostic; directly comparable in KIND to the P428 clean family but a different run)")
    cg_r = [res27["cg"]["sefer_off"][i][0] / res27["cg"]["sefer_on"][i][0]
            for i in range(2)]
    out += [f"- P427 Callgrind OFF/ON window-Ir ratios (2 reps): {cg_r[0]:.6f}, {cg_r[1]:.6f} (median {statistics.median(cg_r):.6f}; Ir = instruction count, NOT time)",
            f"- P427 route-changed reps: {res27['route_changed_reps']}/{REPS}; P427 corrected-RSS risk reps: {res27['risks']}/{REPS}",
            f"- P428-vs-P427 symmetry note: the P428 F0 ON/mi decision metric (free_only_ns, symmetric fold) and the P427 ON/mi metric (whole free_window_ns, asymmetric diagnostics) are DIFFERENT metrics under DIFFERENT validity conditions; this digest reports both verbatim and draws NO cross-protocol conclusion.", ""]
    out += p427_vs_p428_table(res, res27)
    return out

def verdict_wording(verdict: str) -> str:
    body = verdict.split("verdict:", 1)[1].strip()
    for word in ("INSUFFICIENT", "UNKNOWN", "HEADROOM ONLY"):
        if body.startswith(word):
            return body
    fail(f"unrecognized reducer verdict: {verdict!r}")

def _ci(st: dict) -> str:
    return f"{st['geomean']:.6f} [{st['ci_lo']:.6f}, {st['ci_hi']:.6f}]"

def csv_rows(per_job: list[dict]) -> list[dict]:
    # Every value originates in a reducer result structure (res / res27) or
    # the manifest header — nothing hand-entered.
    rows = []
    for job in per_job:
        res, man = job["res"], job["man"]
        base = {"scenario": res["scenario"], "series": "p428",
                "archive_run": man["run"], "slot_commit": man["slot_commit"],
                "repeats": REPS}

        def row(metric, value, unit, series="p428"):
            rows.append({**base, "series": series, "metric": metric,
                         "value": value, "unit": unit})
        f = res["fam"]
        row("F0 ON/mi free_only_ns geomean [95% CI] (PRIMARY decision metric)",
            _ci(f["f0 ON/mi"]),
            "UNITLESS paired ratio (sefer_on window_split.free_only_ns / mi "
            "window_split.free_only_ns, ns)")
        row("F0 ON/mi preregistered verdict", verdict_wording(job["verdict"]),
            "reducer verdict (imported _print_decision_p428)")
        for s in SERIES:
            for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF"):
                row(f"{s} {label} geomean [95% CI]", _ci(f[f"{s} {label}"]),
                    "UNITLESS paired ratio (window ns)")
                for fld in WIN_FIELDS:
                    row(f"{s} {fld} {label} geomean [95% CI]",
                        _ci(f[f"{s} {fld} {label}"]),
                        f"UNITLESS paired ratio ({fld} ns)")
        if res["scenario"] == "growmix":
            for s in SERIES:
                for label in ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF"):
                    row(f"{s} shuffle_ns {label} geomean [95% CI]",
                        _ci(f[f"{s} shuffle_ns {label}"]),
                        "UNITLESS paired ratio (shuffle_ns ns; growmix only)")
        for arm, fld, med in arm_split_medians(res):
            row(f"median {arm} {fld}", f"{med:.1f}",
                "nanoseconds (median of 20 per-rep window_split values)")
        for b in LABEL_BASE:
            row(f"F1/F0 {b} geomean [95% CI]", _ci(f[f"F1/F0 {b}"]),
                "UNITLESS paired ratio (F1/F0 free_window_ns, same seed per rep)")
        row("F1/F0 replay sefer_on geomean [95% CI]",
            _ci(f["F1/F0 replay sefer_on"]),
            "UNITLESS paired ratio (replay_ns ns)")
        for rep in range(1, REPS + 1):
            f0v = res["win"]["f0"]["sefer_on"][rep]["replay_ns"]
            f1v = res["win"]["f1"]["sefer_on"][rep]["replay_ns"]
            if f0v is None or f1v is None:
                fail(f"{res['scenario']} rep{rep}: null armed sefer_on replay_ns")
            row(f"raw armed sefer_on replay_ns rep{rep} (F0, F1)", f"{f0v}, {f1v}",
                "nanoseconds (raw res['win'][series]['sefer_on'][rep]"
                "['replay_ns'], F0 value first)")
        row("clean sefer/mi ns_per_op geomean [95% CI]", _ci(f["clean sefer/mi"]),
            "UNITLESS ratio (clean sefer ns/op / clean mi ns/op)")
        cg_r = [res["cg"]["sefer_off"][i][0] / res["cg"]["sefer_on"][i][0]
                for i in range(2)]
        row("Callgrind OFF/ON window-Ir median (2 reps)",
            f"{statistics.median(cg_r):.6f}",
            "UNITLESS Ir/Ir instruction-count ratio (NOT time)")
        for s in SERIES:
            rr = res["rss"][s]
            imax = max(range(REPS), key=lambda i: rr["ratios"][i])
            dmax = max(range(REPS), key=lambda i: rr["deltas"][i])
            row(f"{s} corrected RSS risk reps (both rule halves)",
                f"{rr['risks']}/{REPS}", "count out of 20 reps")
            row(f"{s} max per-rep corrected max/min peak_rss ratio (rep{imax + 1})",
                f"{rr['ratios'][imax]:.6f}",
                "UNITLESS (max(OFF, corrected ON) / min, peak_rss bytes)")
            row(f"{s} max per-rep corrected |OFF-corrected ON| delta (rep{dmax + 1})",
                f"{rr['deltas'][dmax]:.1f}", "MiB (source peak_rss bytes)")
        row("F0 route_changed reps", f"{res['route_changed_reps']['f0']}/{REPS}",
            "count out of 20 reps (reported, never rejected)")
        row("window_split maximum observed signed (sum - full)",
            str(res["split_max_diff_ns"]),
            "nanoseconds (max signed (sum - full) across all diagnostic "
            "records; reducer tolerance 100000 ns)")
        # P427 reference rows (from the IMPORTED P427 reducer)
        res27, f27 = job["res27"], job["res27"]["fam"]
        def row(metric, value, unit, series="p427-reference",
                b={**base, "series": "p427-reference",
                   "archive_run": job["man27"]["run"],
                   "slot_commit": job["man27"]["slot_commit"]}):  # noqa: F811
            rows.append({**b, "metric": metric, "value": value, "unit": unit})
        row("P427 ON/mi free_window_ns geomean [95% CI]", _ci(f27["ON/mi"]), "UNITLESS paired ratio (P427 whole-window ns; ASYMMETRIC diagnostics)")
        row("P427 ON/mi preregistered verdict", verdict_wording(job["verdict27"]), "reducer verdict (imported p427 _print_decision)")
        row("P427 clean sefer/mi ns_per_op geomean [95% CI]",
            _ci(f27["clean sefer/mi"]), "UNITLESS ratio (clean sefer ns/op / clean mi ns/op)")
        row("P427 route_changed / rss risk reps",
            f"{res27['route_changed_reps']}/{REPS} / {res27['risks']}/{REPS}", "counts out of 20 reps")
    return rows

CSV_FIELDS = ["scenario", "series", "archive_run", "slot_commit", "repeats",
              "metric", "value", "unit"]

def render_block(per_job: list[dict]) -> str:
    lines = [BEGIN_MARK, "",
             "# P428 symmetric free-order-fold window results digest (GENERATED — task #431)", "",
             f"Generator: `{GENERATOR_REL}` (stdlib only, `python -B -I`). Verify byte-exactness with: `{CHECK_CMD}`.", "",
             "Provenance and limits: ALL figures below come from the committed archive `docs/perf/p428/results/` via the imported reducer `p428_slot_tools.run_reduce` (and, for the comparison section, the committed `docs/perf/p427/results/` via the imported `p427_slot_tools.run_reduce`); no analysis table exists and no supplied offline log was read. Archive integrity (every `manifest.sha256` line's sha256 AND byte size vs the actual bytes — verbatim files, the two gzip pack containers (listed in the manifest and hash/size-checked on disk), and decoded pack entries against their tagged manifest records; exact entry counts 160 win / 40 clean per scenario, gzip validity, exactly the two scenario dirs, slot journals, smoke-record schema via the reducer's own loader, and `bin.sha256` binary identity: exactly two lines with two DISTINCT 64-hex hashes over the target-clean/target-diag binaries; the executable binaries are NOT archived) was validated by this digest before any figure was produced. Units: `window_split` fields and `free_window_ns` = nanoseconds; clean `ns_per_op` = nanoseconds per operation; Callgrind `Ir` = instruction count (NEVER time); `peak_rss` = BYTES, RSS deltas = MiB. The two jobs are reported independently and NEVER pooled or cross-compared. Percentages always state numerator and denominator. No absolute machine path appears in this block.", ""]
    for job in per_job:
        lines += job_section(job["res"], job["man"], job["binaries"])
        lines += p427_section(job["res27"], job["man27"], job["res"])
    lines += [END_MARK, ""]
    return "\n".join(lines)

def assert_no_machine_paths(text: str) -> None:
    bad = [t for t in ("D:/", "D:\\", "C:/", "C:\\", "/home/", "/Users/",
                       "/mnt/", os.sep + "dev" + os.sep + "rust")
           if t in text]
    if bad:
        fail(f"generated block contains a machine-path-looking token: {bad}")

def splice_block(report_path: str, block: str, check_only: bool) -> None:
    if not os.path.isfile(report_path):
        if check_only:
            fail(f"{REPORT_REL}: report file missing for --check-report")
        print(f"NOTE: {REPORT_REL} does not exist yet (the narrative report "
              "is prepared by a separate step using the stable markers "
              "below); no report file was written.")
        return
    text = read_text(report_path)
    try:
        i = text.index(BEGIN_MARK)
        j = text.index(END_MARK) + len(END_MARK)
        if j < i:
            raise ValueError
    except ValueError:
        fail(f"{REPORT_REL}: BEGIN/END generated markers not found")
    current = text[i:j]
    if check_only:
        if current != block.rstrip("\n"):
            k = next((k for k, (a, b) in enumerate(zip(current, block))
                      if a != b), min(len(current), len(block)))
            fail(f"{REPORT_REL}: generated block differs from committed block "
                 f"at offset {k}")
        print(f"OK: {REPORT_REL} generated block is byte-identical")
        return
    new_block = block.rstrip("\n")
    if not new_block.endswith(END_MARK):
        fail("generated block does not end with the END marker after "
             "normalization; refusing to splice")
    new_text = text[:i] + new_block + text[j:]
    with open(report_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_text)


def run_job(scen: str) -> dict:
    scendir = os.path.join(RESULTS_DIR, scen)
    if not os.path.isdir(scendir):
        fail(f"missing committed job dir {RESULTS_DIR}/{scen}")
    man = load_manifest(scendir, scen)
    validate_manifest_and_files(scendir, scen, man)
    packs = validate_packs(scendir, scen, man)
    binaries = validate_binaries(scendir, scen)
    validate_journals(scendir, scen)
    validate_smoke(scendir, scen)
    res = place_and_reduce(scendir, scen, packs)
    _dtext, verdict = decision_block(res)   # also proves the verdict line
    man27 = load_manifest(os.path.join(P427_RESULTS_DIR, scen), scen)
    res27 = place_and_reduce_p427(os.path.join(P427_RESULTS_DIR, scen), scen)
    _dtext27, verdict27 = decision_block_p427(res27)
    return {"res": res, "man": man, "binaries": binaries, "verdict": verdict,
            "res27": res27, "man27": man27, "verdict27": verdict27}

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--check-report", metavar="P", default=None)
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        # Reducer selftests only (synthetic fixtures; no measurements).
        for mod, name in ((p428_tools, "p428_slot_tools"),
                          (p427_tools, "p427_slot_tools")):
            with tempfile.TemporaryDirectory(prefix="p428_selftest_") as tmp:
                rc = mod.main(["selftest", tmp])
            if rc != 0:
                fail(f"{name} selftest failed (rc={rc})")
            print(f"OK: {name} selftest passed")
        # splice_block idempotence on a synthetic report (no committed paths).
        with tempfile.TemporaryDirectory(prefix="p428_splice_selftest_") as tmp:
            rep = os.path.join(tmp, "report.md")
            block = BEGIN_MARK + "\n\nsynthetic generated block\n\n" + END_MARK + "\n"
            with open(rep, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("before\n" + BEGIN_MARK + "\nOLD\n" + END_MARK + "\n\nafter\n")
            splice_block(rep, block, check_only=False)
            with open(rep, encoding="utf-8") as fh:
                first = fh.read()
            splice_block(rep, block, check_only=False)
            with open(rep, encoding="utf-8") as fh:
                second = fh.read()
            if first != second:
                fail("splice_block selftest failed: second splice changed the report")
            print("OK: splice_block idempotence selftest passed")
        # window-split descriptive block shuffles: growmix must emit each
        # shuffle group signature exactly once (four label pairs per series),
        # grow64 none (regression for shuffle block inside the label loop).
        labels = ("ON/mi", "OFF/mi", "OFF_control/OFF", "ON/OFF")
        for scen in SCENARIOS:
            fam = {}
            def add_fam(label):
                fam[label] = paired_stats([1.0] * REPS, [1.0] * REPS, label)
            for s in SERIES:
                for label in labels:
                    for fld in WIN_FIELDS:
                        add_fam(f"{s} {fld} {label}")
                if scen == "growmix":
                    for label in labels:
                        add_fam(f"{s} shuffle_ns {label}")
            block = "\n".join(window_split_lines({"scenario": scen, "fam": fam}))
            for s in SERIES:
                for label in labels:
                    sig = f"family {s} shuffle_ns {label} ("
                    n = sum(1 for ln in block.splitlines() if ln.startswith(sig))
                    want = 1 if scen == "growmix" else 0
                    if n != want:
                        fail(f"window-split block selftest: {scen} {sig!r} "
                             f"appeared {n} times, expected {want}")
            print(f"OK: window-split shuffle-once selftest passed ({scen})")
        return 0

    present = sorted(d for d in os.listdir(RESULTS_DIR)
                     if os.path.isdir(os.path.join(RESULTS_DIR, d)))
    if present != sorted(SCENARIOS):
        fail(f"results/ must contain EXACTLY the two scenario dirs "
             f"{SCENARIOS}, got {present}")
    per_job = [run_job(s) for s in SCENARIOS]
    block = render_block(per_job)
    assert_no_machine_paths(block)
    rows = csv_rows(per_job)
    for r in rows:
        if set(r.keys()) != set(CSV_FIELDS):
            fail(f"CSV row field mismatch: {sorted(r.keys())}")

    if args.print:
        sys.stdout.write(block)
        return 0
    if not args.check_report:
        with open(CSV_PATH, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {CSV_REL} ({len(rows)} data rows)")
    splice_block(args.check_report or REPORT_PATH, block,
                 check_only=args.check_report is not None)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        sys.exit(1)
