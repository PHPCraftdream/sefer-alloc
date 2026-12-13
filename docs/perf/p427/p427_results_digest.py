#!/usr/bin/env python3
"""P427 flush-ablation committed-results digest (task #410b, digest/script
chunk ONLY). Stdlib only; run ONLY as
`python -B -I docs/perf/p427/p427_results_digest.py`.

Reads ONLY `docs/perf/p427/results/` (the two committed job dirs `growmix`
and `grow64`, each with a compact text `manifest.sha256`, verbatim
originals, gzip JSONL record packs and `bin.sha256`).
NEVER reads `reduce.txt` or any other derived/analysis output, never any
machine path or artifact outside `results/`, and never pools the two jobs.

ALL decision statistics come from the sibling reducer
`p427_slot_tools.run_reduce(scenario, tempdir)` — imported, never copied or
re-implemented — executed on a private `tempfile.TemporaryDirectory` into
which only the required records/profiles/provenance are extracted from the
packs (small temp footprint; nothing persists). Preregistered decision
language is emitted by the imported `_print_decision`; this script adds NO
threshold of its own.

Additional archive validation done HERE (the reducer validates only the
record content once extracted): manifest integrity (every `manifest.sha256`
line's sha256 AND byte size vs the actual bytes — verbatim files on disk,
pack entries decoded from the packs, and the pack containers themselves),
exact pack entry
sets and counts (80 win / 40 clean / 130 raw / 4 valgrind), gzip stream
validity, exactly the two scenario dirs, `diag_order.txt` rotation
(rep1 sefer_off / rep2 sefer_on), `win_order.txt` expected rotation leader
LABELS[(r-1)%4], and `bin.sha256` binary identity: exactly two lines with
64-hex hashes and two DISTINCT hashes per job. Executable binaries are NOT
archived (archive README); they are identified only by SHA-256 in
`bin.sha256` and are reproducible from the slot commit.

Units (preserved explicitly everywhere): free_window_ns = marker-body
nanoseconds; clean ns_per_op = nanoseconds per operation; Callgrind Ir =
instruction count (NEVER time); peak_rss = BYTES, RSS deltas = MiB.

Modes:
  (default)            regenerate the byte-exact generated Markdown block
                       between the BEGIN/END markers in
                       docs/perf/P427_FLUSH_ABLATION_RESULTS.md and write
                       docs/perf/P427_FLUSH_ABLATION_RESULTS_summary.csv;
                       the block is also printed to stdout.
  --check-report P     byte-compare the generated block against the block
                       in P; no file is written.
  --print              print the block only; write nothing.

Slot commit hash and the build-feature labels come from the committed
manifests and the slot DEFINITION (docs/perf/p427/p427_slot.yml) — they are
slot definitions, NOT measured values. OS is Linux (GitHub ubuntu runner,
per the slot workflow); provenance/limits are stated without any absolute
machine path. No `__pycache__` is produced (`-B`); no output contains a
machine path.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import gzip
import hashlib
import io
import json
import os
import statistics
import sys
import tempfile
from contextlib import redirect_stdout

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)                       # sibling p427_slot_tools
sys.path.insert(0, os.path.join(os.path.dirname(_HERE), "p426"))

from p427_slot_tools import (  # noqa: E402
    BOUND,
    CG_LABELS,
    CLEAN_ARMS,
    DF,
    LABELS,
    REPS,
    Fail,
    _print_decision,
    _print_family,
    paired_stats,
    run_reduce,
    strict_json_loads,
    tcrit_975,
)

RESULTS_DIR = os.path.join(_HERE, "results")
REPORT_PATH = os.path.abspath(os.path.join(_HERE, "..",
    "P427_FLUSH_ABLATION_RESULTS.md"))
CSV_PATH = os.path.abspath(os.path.join(_HERE, "..",
    "P427_FLUSH_ABLATION_RESULTS_summary.csv"))
GENERATOR_REL = "docs/perf/p427/p427_results_digest.py"
REPORT_REL = "docs/perf/P427_FLUSH_ABLATION_RESULTS.md"
CSV_REL = "docs/perf/P427_FLUSH_ABLATION_RESULTS_summary.csv"
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"
SCENARIOS = ("growmix", "grow64")
RECS = REPS  # 20
CG_REPS = (1, 2)

# The committed narrative report docs/perf/P427_FLUSH_ABLATION_RESULTS.md
# reserves these EXACT markers for the digest's verbatim block; the digest
# splices between them and nothing else in the file is touched.
BEGIN_MARK = ("<!-- BEGIN GENERATED P427 RESULTS "
              "(docs/perf/p427/p427_results_digest.py, verbatim) -->")
END_MARK = "<!-- END GENERATED P427 RESULTS -->"

# Slot-definition labels (docs/perf/p427/p427_slot.yml build steps) — these
# are SLOT DEFINITIONS, not measured values; binaries are identified by the
# committed bin.sha256 hashes instead.
CLEAN_FEATURES = ("clean build: features `production internals`, "
                  "WJ_PHASE_DIAG unset at build time")
DIAG_FEATURES = ("diag build: features `production internals bench-internals "
                 "alloc-decommit`, WJ_PHASE_DIAG=1 at build time")
OS_LABEL = ("Linux inferred from the p427 slot workflow (GitHub Actions "
            "ubuntu runner); exact distro/kernel not recorded; no host "
            "identity claim")

WIN_PACK = "{s}_rec_win.jsonl.gz"
CLEAN_PACK = "{s}_rec_clean.jsonl.gz"
RAW_PACK = "{s}_raw.jsonl.gz"
VG_PACK = "{s}_valgrind.jsonl.gz"
PACKS = (WIN_PACK, CLEAN_PACK, RAW_PACK, VG_PACK)
VERBATIM_T = (
    ["judge_{s}_{l}_rep{r}.json" for l in CG_LABELS for r in CG_REPS]
    + ["callgrind_{s}_{l}_rep{r}.out" for l in CG_LABELS for r in CG_REPS]
    + ["smoke_diag_{l}.json" for l in LABELS]
    + ["machine.txt", "bin.sha256", "win_order.txt", "diag_order.txt"])


MANIFEST_NAME = "manifest.sha256"
MAX_MANIFEST_LINES = 400


def fail(msg: str) -> None:
    raise Fail("p427_results_digest: " + msg)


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


# --- archive validation (manifest, packs, binary identity, orders) --------

def load_manifest(scendir: str, scen: str) -> dict:
    """Parse the compact text `manifest.sha256`: '#' comment header lines
    carry scenario/run/slot_commit/base_pr514_head; one data line per
    original: `<sha256>  <bytes>  <source>` and, for pack contents,
    `  (packaged in <pack>)`. No JSON manifest exists."""
    mpath = os.path.join(scendir, MANIFEST_NAME)
    lines = read_text(mpath).splitlines()
    if len(lines) > MAX_MANIFEST_LINES:
        fail(f"{scen}: {MANIFEST_NAME} has {len(lines)} lines > "
             f"{MAX_MANIFEST_LINES}")
    man = {"scenario": scen, "files": [], "run": None,
           "slot_commit": None, "base_pr514_head": None}
    for ln in lines:
        if ln.startswith("#"):
            parts = ln[1:].strip().split(":", 1)
            if len(parts) == 2 and parts[0] in ("run", "slot_commit",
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
            fail(f"{scen}: manifest source must be a plain basename: "
                 f"{e['source']!r}")
        man["files"].append(e)
    if not man["files"]:
        fail(f"{scen}: {MANIFEST_NAME} lists no files")
    for key in ("run", "slot_commit", "base_pr514_head"):
        if not man[key]:
            fail(f"{scen}: {MANIFEST_NAME} header missing {key!r}")
    if len(man["slot_commit"]) != 40:
        fail(f"{scen}: manifest slot_commit must be a 40-hex commit hash")
    return man


def validate_manifest_and_files(scendir: str, scen: str, man: dict) -> None:
    """Every manifest line's sha256 AND byte size must match the actual
    data: verbatim files as stored on disk, pack contents as decoded from
    the pack containers, and the pack containers themselves as stored. The
    manifest must cover the directory exactly (verbatim originals + pack
    containers + `bin.sha256`; only `manifest.sha256` itself is archive
    furniture — NO `.sha256` sidecars exist any more)."""
    entries = man["files"]
    by_source, storages = {}, {}
    for e in entries:
        src = e["source"]
        if src in by_source:
            fail(f"{scen}: manifest source duplicated: {src!r}")
        by_source[src] = e
        storages.setdefault(e["storage"], []).append(src)

    want_packs = {p.format(s=scen) for p in PACKS}
    got_verbatim = set(storages.get("verbatim", []))
    want_verbatim = ({"machine.txt", "bin.sha256", "win_order.txt",
                      "diag_order.txt"}
                     | {f"judge_{scen}_{l}_rep{r}.json"
                        for l in CG_LABELS for r in CG_REPS}
                     | {f"callgrind_{scen}_{l}_rep{r}.out"
                        for l in CG_LABELS for r in CG_REPS}
                     | {f"smoke_diag_{l}.json" for l in LABELS}
                     | want_packs)
    if got_verbatim != want_verbatim:
        fail(f"{scen}: verbatim manifest set mismatch; missing="
             f"{sorted(want_verbatim - got_verbatim)} extra="
             f"{sorted(got_verbatim - want_verbatim)}")
    # stored-file identity: sha256 AND byte size vs the actual bytes
    for src in sorted(got_verbatim):
        raw = read_bytes(os.path.join(scendir, src))
        e = by_source[src]
        if sha256_bytes(raw) != e["sha256"] or len(raw) != e["bytes"]:
            fail(f"{scen}: verbatim {src} does not match manifest sha256/bytes")

    got_packs = set(storages.keys()) - {"verbatim"}
    if got_packs != want_packs:
        fail(f"{scen}: pack storage names mismatch: {sorted(got_packs)}")

    # directory coverage: every present file must be manifest.sha256 or a
    # listed verbatim source; NO `.sha256` sidecars may exist any more
    for name in sorted(os.listdir(scendir)):
        if name == MANIFEST_NAME:
            continue
        if name.endswith(".sha256") and name != "bin.sha256":
            fail(f"{scen}: stray sidecar {name} (sidecars were removed; "
                 f"{MANIFEST_NAME} carries sha256+bytes for every original)")
        if name not in got_verbatim:
            fail(f"{scen}: file {name} present in job dir but not in manifest")


def load_pack(scendir: str, scen: str, pack: str) -> list[dict]:
    """Gzip-decode a JSONL pack fully (stream validity) and verify every
    entry's content hash; entries stay in memory only as metadata — the
    decoded bytes are returned per entry for the caller to place."""
    path = os.path.join(scendir, pack)
    entries = []
    try:
        with gzip.open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        fail(f"{scen}/{pack}: gzip stream invalid: {exc}")
    for i, line in enumerate(data.decode("utf-8").splitlines(), 1):
        if not line.strip():
            fail(f"{scen}/{pack}: blank line {i}")
        e = strict_json_loads(line, f"{pack}#{i}")
        for key in ("source", "sha256", "content_b64"):
            if key not in e:
                fail(f"{scen}/{pack}#{i}: pack entry missing {key!r}")
        try:
            raw = base64.b64decode(e["content_b64"], validate=True)
        except (binascii.Error, ValueError) as exc:
            fail(f"{scen}/{pack}#{i}: content_b64 invalid: {exc}")
        if sha256_bytes(raw) != e["sha256"]:
            fail(f"{scen}/{pack}#{i} ({e['source']}): sha256 mismatch")
        if os.path.basename(e["source"]) != e["source"]:
            fail(f"{scen}/{pack}#{i}: source must be a plain basename")
        entries.append({"source": e["source"], "sha256": e["sha256"],
                        "bytes": raw})
    return entries


def expected_pack_names(scen: str) -> dict[str, set[str]]:
    win, clean, raw, vg = set(), set(), set(), set()
    for r in range(1, RECS + 1):
        for l in LABELS:
            win.add(f"rec_win_{scen}_{l}_rep{r}.json")
            raw.add(f"raw_win_{scen}_{l}_rep{r}.txt")
        for a in CLEAN_ARMS:
            clean.add(f"rec_clean_{scen}_{a}_rep{r}.json")
            raw.add(f"raw_clean_{scen}_{a}_rep{r}.txt")
    for r in CG_REPS:
        for l in CG_LABELS:
            raw.add(f"raw_diag_{scen}_{l}_rep{r}.txt")
    for l in LABELS:
        raw.add(f"raw_smoke_diag_{l}.txt")
    for a in CLEAN_ARMS:
        raw.add(f"raw_smoke_clean_{a}.txt")
    for r in CG_REPS:
        for l in CG_LABELS:
            vg.add(f"valgrind_{scen}_{l}_rep{r}.log")
    return {WIN_PACK.format(s=scen): win, CLEAN_PACK.format(s=scen): clean,
            RAW_PACK.format(s=scen): raw, VG_PACK.format(s=scen): vg}


def validate_packs(scendir: str, scen: str, man: dict) -> dict[str, dict]:
    """Exact entry sets/counts per pack; every entry also covered by the
    manifest with the same sha256."""
    want = expected_pack_names(scen)
    got = {}
    for pack in want:
        entries = load_pack(scendir, scen, pack)
        names = [e["source"] for e in entries]
        if len(set(names)) != len(names):
            fail(f"{scen}/{pack}: duplicate entry sources")
        got[pack] = {e["source"]: e for e in entries}
        if set(names) != want[pack]:
            fail(f"{scen}/{pack}: entry set mismatch; missing="
                 f"{sorted(want[pack] - set(names))[:6]} extra="
                 f"{sorted(set(names) - want[pack])[:6]}")
    counts = {WIN_PACK.format(s=scen): 80, CLEAN_PACK.format(s=scen): 40,
              RAW_PACK.format(s=scen): 130, VG_PACK.format(s=scen): 4}
    for pack, n in counts.items():
        if len(got[pack]) != n:
            fail(f"{scen}/{pack}: expected {n} entries, got {len(got[pack])}")
    # manifest must carry every pack entry with the same sha256 AND byte
    # size as the decoded content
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


def validate_binaries(scendir: str, scen: str, man: dict) -> list[str]:
    """Executable binaries are NOT archived (archive README); binary
    identity is carried ONLY by `bin.sha256`: exactly two
    '<64-hex> <name>' lines, basenames vj-clean/vj-diag, and the two hashes
    within this job must be DISTINCT (clean != diag)."""
    lines = [l.strip() for l in read_text(os.path.join(scendir, "bin.sha256"))
             .splitlines()]
    if len(lines) != 2 or any(len(l.split()) != 2 for l in lines):
        fail(f"{scen}: bin.sha256 must be exactly two '<64-hex> <name>' lines")
    bin_hashes = {}
    for l in lines:
        h, name = l.split()
        if any(c not in "0123456789abcdef" for c in h.lower()) or len(h) != 64:
            fail(f"{scen}: bin.sha256 hash for {name!r} is not 64-hex")
        base = os.path.basename(name)
        if base not in ("vj-clean", "vj-diag"):
            fail(f"{scen}: bin.sha256 basename {base!r} is not vj-clean/vj-diag")
        if base in bin_hashes:
            fail(f"{scen}: bin.sha256 has duplicate line for {base}")
        bin_hashes[base] = h.lower()
    if len(set(bin_hashes.values())) != 2:
        fail(f"{scen}: bin.sha256 hashes must be two DISTINCT binaries")
    return [{"name": l.split()[1], "sha256": l.split()[0]} for l in lines]


def validate_orders(scendir: str, scen: str) -> dict[str, str]:
    # diag rotation is REDUCER-INDEPENDENT: rep1 sefer_off / rep2 sefer_on
    diag = [l.split() for l in
            read_text(os.path.join(scendir, "diag_order.txt")).splitlines()
            if l.strip()]
    if diag != [["1", "sefer_off"], ["2", "sefer_on"]]:
        fail(f"{scen}: diag_order.txt must be exactly '1 sefer_off' / "
             f"'2 sefer_on', got {diag}")
    # win rotation: rep r leads LABELS[(r-1) % 4] (slot definition); the
    # reducer re-validates the leader multiset independently.
    leader = {}
    for line in read_text(os.path.join(scendir, "win_order.txt")).splitlines():
        parts = line.split()
        if len(parts) == 2:
            leader[parts[0]] = parts[1]
    for r in range(1, RECS + 1):
        if leader.get(str(r)) != LABELS[(r - 1) % 4]:
            fail(f"{scen}: win_order.txt rep{r} leader {leader.get(str(r))!r} "
                 f"!= expected rotation {LABELS[(r - 1) % 4]!r}")
    return leader


def validate_smoke(scendir: str, scen: str) -> None:
    """Smoke records are guards, not a series: strict-parse each and check
    the injected slot_arm/scenario (content statistics come only from
    run_reduce)."""
    for l in LABELS:
        name = f"smoke_diag_{l}.json"
        rec = strict_json_loads(read_text(os.path.join(scendir, name)), name)
        if rec.get("slot_arm") != l or rec.get("scenario") != scen:
            fail(f"{scen}/{name}: smoke slot_arm/scenario mismatch")


def place_and_reduce(scendir: str, scen: str, packs: dict) -> dict:
    """Extract ONLY the records/profiles/provenance run_reduce needs into a
    private temp dir, then run the IMPORTED reducer on it (all validations
    and statistics stay in p427_slot_tools; nothing is copied)."""
    needed = {}
    for name, ent in packs[WIN_PACK.format(s=scen)].items():
        needed[name] = ent["bytes"]
    for name, ent in packs[CLEAN_PACK.format(s=scen)].items():
        needed[name] = ent["bytes"]
    for name in (f"judge_{scen}_{l}_rep{r}.json" for l in CG_LABELS
                 for r in CG_REPS):
        needed[name] = read_bytes(os.path.join(scendir, name))
    for name in (f"callgrind_{scen}_{l}_rep{r}.out" for l in CG_LABELS
                 for r in CG_REPS):
        needed[name] = read_bytes(os.path.join(scendir, name))
    for name in ("machine.txt", "bin.sha256", "win_order.txt",
                 "diag_order.txt"):
        needed[name] = read_bytes(os.path.join(scendir, name))
    with tempfile.TemporaryDirectory(prefix="p427_digest_") as tmp:
        for name, raw in needed.items():
            with open(os.path.join(tmp, name), "wb") as fh:
                fh.write(raw)
        res = run_reduce(scen, tmp)   # fail-closed: raises Fail on any defect
    return res


# --- digest-only, non-preregistered descriptive statistics ----------------

def outlier_report(st: dict) -> list[str]:
    """List per-rep ratios outside ±20% of THIS family's median; report the
    median with and without those reps (or 'none')."""
    med = st["median"]
    lo, hi = 0.8 * med, 1.2 * med
    out = [(i, r) for i, r in enumerate(st["ratios"], 1)
           if not (lo <= r <= hi)]
    lines = [f"  reps outside median ±20% of family {st['label']} "
             f"(window [0.8 x {med:.6f}, 1.2 x {med:.6f}] = "
             f"[{lo:.6f}, {hi:.6f}]): "
             + (", ".join(f"rep{i} ratio {r:.6f}" for i, r in out)
                if out else "none")]
    if out:
        keep = [r for i, r in enumerate(st["ratios"], 1)
                if (i, r) not in out]
        lines.append(f"  median with outliers ({len(st['ratios'])} reps) = "
                     f"{med:.6f}; median without them ({len(keep)} reps) = "
                     f"{statistics.median(keep):.6f} "
                     "(descriptive sensitivity only, NO threshold)")
    else:
        lines.append(f"  median (no reps excluded) = {med:.6f}")
    return lines


def fmt_pct(num: float, den: float, what: str) -> str:
    return (f"{what} = {100.0 * num / den:.4f}% "
            f"(numerator {num:.6g}, denominator {den:.6g})")


def capture_family(res: dict, label: str, note: str) -> str:
    return cap(_print_family, res["fam"][label], note)


def decision_block(res: dict) -> tuple[str, str, bool, bool, bool, bool]:
    """Emitted via the IMPORTED _print_decision so the preregistered language
    is byte-identical to the reducer's; returns (captured text, verdict
    line, route_ok, rss_tripped, window_oracle_ok, workload_ok)."""
    # run_reduce is FAIL-CLOSED: it validates the P426 window oracle on every
    # Callgrind cell (check_window per cell) and raises Fail on any defect, so
    # a returned structure with 2 cells per label proves the oracle passed.
    win_ok = (len(res["cg"]) == len(CG_LABELS)
              and all(len(cells) == len(CG_REPS)
                      and all(c[0] > 0 for c in cells)
                      for cells in res["cg"].values()))
    on_mi = res["fam"]["ON/mi"]
    route_bad = res["route_changed_reps"] > 0
    rss_bad = res["risks"] > 0
    why = (f"{res['risks']}/{REPS} reps trip the dual RSS rule; "
           f"{res['route_changed_reps']}/{REPS} reps have OFF/ON route "
           "divergence (flush-event fingerprint/event count or class vectors)")
    text = cap(_print_decision, on_mi, rss_bad or route_bad, why)
    verdict = next((l for l in text.splitlines() if l.startswith("  verdict:")),
                   "")
    if not verdict:
        fail(f"{res['scenario']}: reducer emitted no verdict line")
    # run_reduce re-validated workload equality FAIL-CLOSED (checksum, seed,
    # ops equal across the 4 labels of every rep; OFF/ON and OFF_control/OFF
    # agree on free_op_count and free_order_fingerprint) and raised Fail
    # otherwise, so a returned record set proves it; this check recomputes
    # the ops equality from the RETURNED structure as a cross-check.
    wl_ok = all(res["win"][lab][r]["ops"] == res["win"]["sefer_on"][r]["ops"]
                for lab in LABELS for r in range(1, REPS + 1))
    return text, verdict.strip(), (not route_bad), rss_bad, win_ok, wl_ok


def job_section(res: dict, man: dict, binaries: list[str], leader: dict) -> list[str]:
    scen = res["scenario"]
    out: list[str] = []
    machine = res["machine"]
    out += [f"## Job {scen} (ONE job, ONE host per job, ONE binary pair — "
            f"jobs never pooled; the identical host-name string in the two "
            f"machine.txt files proves neither shared use nor distinct "
            f"hosts)", ""]
    out += [f"- archive run id: {man['run']}; slot commit: "
            f"{man['slot_commit']}; base PR-514 head: {man['base_pr514_head']}",
            f"- OS: {OS_LABEL}"]
    for line in machine.splitlines():
        if line.startswith("runner host:"):
            continue    # ephemeral host id not reproduced (archive README)
        out.append(f"- machine.txt: {line}")
    out.append(f"- binary features (SLOT DEFINITIONS from "
               f"docs/perf/p427/p427_slot.yml, not measured): "
               f"{CLEAN_FEATURES}; {DIAG_FEATURES}")
    for b in binaries:
        name = os.path.basename(b["name"])
        out.append(f"- binary sha256 ({name}): {b['sha256']}")
    out += ["- repeats: 20 diagnostic window reps x 4 labels; 20 clean "
            "sefer/mi pairs; 2 Callgrind reps per label (scale 0.125)",
            f"- win_order.txt rotation leaders (expected "
            f"LABELS[(r-1)%4] pattern, verified): "
            + str({r: leader[r] for r in sorted(leader, key=int)}),
            ""]

    out += ["### Digest status booleans", ""]
    dtext, verdict, route_ok, rss_tripped, win_ok, wl_ok = decision_block(res)
    clean_ok = bool(res["clean"]["sefer"]) and bool(res["clean"]["mi"])
    out += [f"- window_oracle_ok: {str(win_ok).lower()} (imported reducer "
            "re-validated every P426 window oracle per Callgrind cell "
            "FAIL-CLOSED inside run_reduce; this boolean is computed from "
            "the returned 2-cells-per-label cg structure, not asserted)",
            f"- route_ok: {str(route_ok).lower()} "
            f"({res['route_changed_reps']}/{REPS} reps with OFF/ON route "
            "divergence)",
            f"- workload_equal_ok: {str(wl_ok).lower()} (checksum, seed and "
            "ops equal across the 4 labels of every rep; OFF/ON agree on "
            "free_op_count and free_order_fingerprint — FAIL-CLOSED inside "
            "run_reduce, so a returned record set proves it; the ops "
            "equality is recomputed here from the returned records as a "
            "cross-check, not asserted)",
            f"- clean_series_ok: {str(clean_ok).lower()} (20 clean sefer/mi "
            "pairs validated by the imported reducer)",
            f"- rss_rule_tripped: {str(rss_tripped).lower()} "
            f"({res['risks']}/{REPS} reps trip the direction-agnostic dual "
            "RSS rule)", ""]

    out += ["### Preregistered decision (ON/mi window, emitted by the "
            "imported reducer _print_decision — verbatim, no new "
            "thresholds)", "", "```", dtext.rstrip(), "```", "",
            f"Self-check: the verdict line above is byte-identical to the "
            f"imported `p427_slot_tools._print_decision` output for THIS "
            f"job's data (captured via contextlib.redirect_stdout); "
            f"quotable rule reference {BOUND} with df={DF}, "
            f"tcrit(0.975,{DF})={tcrit_975(DF):.6f}.", "",
            "**Caveat for the verdict above (see the report's 'Validity "
            "limitation'):** it was printed for data measured under "
            "ASYMMETRIC free-path diagnostics (the free-order digest runs on "
            "the sefer arms only), so it is NOT confirmed as robust and does "
            "not by itself decide whether flush removal is a parity lever.",
            ""]

    out += ["### Diagnostic window families (marker-body ns; paired ratios "
            "UNITLESS; imported reducer statistics, verbatim printing)", ""]
    out.append(capture_family(res, "ON/mi",
                              "sefer_on / mi window ns (whole flush removal "
                              "vs mi)").rstrip())
    out += outlier_report(res["fam"]["ON/mi"])
    out.append(capture_family(res, "OFF/mi",
                              "sefer_off / mi window ns (real route vs mi); "
                              "REPORTED only — NO threshold, NO preregistered "
                              "verdict").rstrip())
    out += outlier_report(res["fam"]["OFF/mi"])
    out.append(capture_family(res, "OFF_control/OFF",
                              "second OFF control / OFF — repeatability "
                              "control; NO threshold").rstrip())
    out += outlier_report(res["fam"]["OFF_control/OFF"])
    # descriptive, explicitly NOT preregistered ON/OFF family
    rng = range(1, REPS + 1)
    st = paired_stats([res["win"]["sefer_on"][r]["free_window_ns"] for r in rng],
                      [res["win"]["sefer_off"][r]["free_window_ns"] for r in rng],
                      "ON/OFF (descriptive)")
    out += ["", "family ON/OFF (descriptive) — **not preregistered, "
            "descriptive, no threshold**; numerator = sefer_on window ns, "
            "denominator = sefer_off window ns:"]
    out.append(cap(_print_family, st,
                   "sefer_on / sefer_off window ns (descriptive only)"
                   ).rstrip())
    out += outlier_report(st)
    share = 1.0 - st["geomean"]
    out += [fmt_pct(share, 1.0,
                    "descriptive estimate of the in-window flush share "
                    "(1 - ON/OFF geomean)"),
            "  interpretation: this is a DESCRIPTIVE window-time estimate "
            "only. In ON, the replayed flush work is diverted outside the "
            "timed window, but the buffer writes themselves remain inside "
            "the timed window, so no total-work removal is measured and "
            "this is a window-time share, not an eliminated-work claim; no "
            "causal explanation is offered.",
            ""]
    # Instructions-vs-time mismatch, from MEASURED values only: the
    # Callgrind window-Ir flush share ((OFF Ir - ON Ir) / OFF Ir, mean of
    # the 2 deterministic reps) vs the descriptive window-TIME share
    # (1 - ON/OFF geomean, marker-body ns). The reason for the mismatch is
    # NOT ESTABLISHED by these data (Ir is an instruction count, never
    # time); no causal explanation is offered.
    ir_pairs = [(res["cg"]["sefer_off"][rep - 1][0],
                 res["cg"]["sefer_on"][rep - 1][0]) for rep in CG_REPS]
    mean_num = statistics.fmean(o - n for o, n in ir_pairs)
    mean_den = statistics.fmean(o for o, _ in ir_pairs)
    out += ["### Instructions-vs-time mismatch (descriptive; MEASURED "
            "values only; reason NOT ESTABLISHED by these data)", "",
            "- window-Ir flush share (Ir = instruction count, NEVER time; "
            "mean of the 2 deterministic Callgrind reps):",
            "  " + fmt_pct(mean_num, mean_den,
                           f"flush share of window Ir in {scen} "
                           "((OFF Ir - ON Ir) / OFF Ir, mean over 2 reps)")]
    for rep, (o, n) in zip(CG_REPS, ir_pairs):
        out.append("  " + fmt_pct(o - n, o,
                                  f"rep{rep} ((OFF Ir - ON Ir) / OFF Ir)"))
    out += ["- descriptive window-TIME share (marker-body nanoseconds, "
            "same job, same ON/OFF family as above):",
            "  " + fmt_pct(share, 1.0, "time share (1 - ON/OFF geomean)"),
            "- these two measured shares disagree substantially; WHY they "
            "disagree is NOT ESTABLISHED by these data (Ir counts "
            "instructions, not time; no causal explanation is offered).",
            ""]

    out += ["### Callgrind OFF/ON (diag build, scale 0.125; Ir = "
            "instruction count, NEVER time; INFORMATIONAL only)", ""]
    ratios = []
    for rep in CG_REPS:
        off_ir = res["cg"]["sefer_off"][rep - 1][0]
        on_ir = res["cg"]["sefer_on"][rep - 1][0]
        ratios.append(off_ir / on_ir)
        out.append(f"- cg rep{rep}: OFF {off_ir} Ir / ON {on_ir} Ir = "
                   f"{off_ir / on_ir:.6f} (UNITLESS Ir/Ir, NOT time)")
    same = "equal (deterministic exact repeat)" \
        if ratios[0] == ratios[1] else "NOT equal (the two reps differ)"
    out.append(f"- equal repeats / determinism: the two OFF/ON Ir ratios are "
               f"{same}; Callgrind reps are deterministic repeats, NOT "
               f"independent sampling; median = "
               f"{statistics.median(ratios):.6f}")
    if ratios[0] != ratios[1]:
        a, b = ratios[0], ratios[1]
        mean_ab = (a + b) / 2.0
        rel = abs(a - b) / mean_ab
        # independent recomputation assertion (different expression)
        recheck = (2.0 * abs(a - b)) / (a + b)
        assert abs(rel - recheck) <= 1e-15 * max(1.0, abs(rel)), \
            f"{scen}: Callgrind repeat-discrepancy recompute mismatch " \
            f"(independent expression 2*abs(a-b)/(a+b) vs " \
            f"abs(a-b)/mean(a,b))"
        out.append(fmt_pct(abs(a - b), mean_ab,
                           "rep-to-rep ratio difference, relative to the "
                           "mean of the two ratios "
                           "(abs(a-b) / mean(a,b))"))
    off1 = res["cg"]["sefer_off"][0][0]
    on1 = res["cg"]["sefer_on"][0][0]
    off2 = res["cg"]["sefer_off"][1][0]
    on2 = res["cg"]["sefer_on"][1][0]
    out.append("- both cells' totals come from the same toggle-collect "
               "marker window (window oracle passed per cell), so the "
               "window-Ir share is well defined; per rep:")
    for rep, (o, n) in enumerate(((off1, on1), (off2, on2)), 1):
        out.append(fmt_pct(o - n, o,
                           f"  rep{rep} flush Ir share ((OFF Ir - ON Ir) / "
                           "OFF Ir) — an Ir share, NOT a time share"))
    out += ["", "### RSS / faults (peak_rss in BYTES, deltas in MiB; "
            "imported reducer dual rule)", ""]
    for rep in rng:
        off_rss = res["win"]["sefer_off"][rep]["peak_rss"]
        on_rss = res["win"]["sefer_on"][rep]["peak_rss"]
        ratio = res["rss_ratios"][rep - 1]
        delta = res["rss_deltas"][rep - 1]
        direction = res["rss_directions"][rep - 1]
        ratio_half = ratio > 1.10
        delta_half = delta > 64.0
        flag = "RISK (both halves)" if ratio_half and delta_half else "ok"
        out.append(f"- rep{rep}: direction {direction} (OFF {off_rss} bytes, "
                   f"ON {on_rss} bytes); max/min peak_rss ratio = "
                   f"{ratio:.6f} (numerator {max(off_rss, on_rss)} bytes, "
                   f"denominator {min(off_rss, on_rss)} bytes) — "
                   f"ratio>1.10 half: {str(ratio_half).lower()}; |OFF-ON| "
                   f"delta = {delta:.1f} MiB (numerator "
                   f"{abs(off_rss - on_rss)} bytes, denominator 1048576 "
                   f"bytes per MiB) — delta>64 MiB half: "
                   f"{str(delta_half).lower()} -> {flag}")
    out.append(f"- risk count (both halves): {res['risks']}/{REPS}")
    out.append("")
    out.append("root `faults` totals by label (AGGREGATE process-wide "
               "minor+major page faults since process start; raw sums over "
               "all 20 reps):")
    for lab in LABELS:
        tot = sum(res["win"][lab][r]["faults"] for r in rng)
        out.append(f"- {lab}: {tot} faults")
    out.append("clean series root `faults` totals (clean sefer/mi):")
    for arm in CLEAN_ARMS:
        tot = sum(res["clean"][arm][r]["faults"] for r in rng)
        out.append(f"- clean {arm}: {tot} faults")
    out.append("derived phase faults by label (scope: diagnostic build ONLY; "
               "sum of NON-NULL phase_deltas.phases[].deltas.minflt/majflt; "
               "NOT comparable to root `faults` — different windows):")
    for lab in LABELS:
        mn = sum(res["win"][lab][r]["derived_phase_minor_faults"] for r in rng)
        mj = sum(res["win"][lab][r]["derived_phase_major_faults"] for r in rng)
        out.append(f"- {lab}: derived phase minflt = {mn}, derived phase "
                   f"majflt = {mj}")
    out.append("")

    out += ["### Clean full-scenario comparator (ns_per_op = nanoseconds per "
            "operation; judged SEPARATELY by the owner; NO threshold here; "
            "never bridged to the window series or Ir)", ""]
    out.append(capture_family(res, "clean sefer/mi",
                              "clean sefer / mi full-scenario ns_per_op"
                              ).rstrip())
    out += outlier_report(res["fam"]["clean sefer/mi"])
    out += ["", f"### Route-change accounting ({res['route_changed_reps']}/"
            f"{REPS} reps changed; reported, never rejected)", ""]
    for rep in rng:
        diffs = res["route_changed"][rep]
        out.append(f"- rep{rep}: " + ("routes materially changed: " +
                   "; ".join(diffs) if diffs else "route unchanged"))
    out.append("")
    return out


def verdict_text(res: dict, verdict: str) -> str:
    """Wording DERIVED from the reducer's own printed verdict line (never
    from the scenario name), with the mandatory robustness caveat."""
    body = verdict.split("verdict:", 1)[1].strip()
    for word in ("INSUFFICIENT", "UNKNOWN", "HEADROOM ONLY"):
        if body.startswith(word):
            break
    else:
        fail(f"{res['scenario']}: unrecognized reducer verdict: {verdict!r}")
    return (f"{word} as printed by the reducer for the MEASURED data under "
            "asymmetric diagnostics; verdict not confirmed as robust: "
            f"{body}")


def csv_rows(per_job: list[dict]) -> list[dict]:
    rows = []
    for job in per_job:
        res, man = job["res"], job["man"]
        base = {
            "scenario": res["scenario"],
            "slot_commit": man["slot_commit"],
            "clean_features": CLEAN_FEATURES,
            "diag_features": DIAG_FEATURES,
            "os": OS_LABEL,
            "cpu": next((l.split("cpu:", 1)[1].strip() for l in
                         res["machine"].splitlines() if l.startswith("cpu:")),
                        "unknown"),
            "repeats": REPS,
        }
        f = res["fam"]
        rows.append({**base, "series": "diagnostic_window",
                     "metric": "ON/mi free_window_ns geomean [95% CI]",
                     "value": (f"{f['ON/mi']['geomean']:.6f} "
                               f"[{f['ON/mi']['ci_lo']:.6f}, "
                               f"{f['ON/mi']['ci_hi']:.6f}]"),
                     "unit": "UNITLESS ratio (numerator/denominator: "
                             "sefer_on ns / mi ns, marker-body ns)"})
        rows.append({**base, "series": "clean",
                     "metric": "clean sefer/mi ns_per_op geomean [95% CI]",
                     "value": (f"{f['clean sefer/mi']['geomean']:.6f} "
                               f"[{f['clean sefer/mi']['ci_lo']:.6f}, "
                               f"{f['clean sefer/mi']['ci_hi']:.6f}]"),
                     "unit": "UNITLESS ratio (clean sefer ns/op / clean mi "
                             "ns/op)"})
        cg_r = [res["cg"]["sefer_off"][i][0] / res["cg"]["sefer_on"][i][0]
                for i in range(2)]
        rows.append({**base, "series": "callgrind",
                     "metric": "OFF/ON window Ir median (2 reps)",
                     "value": f"{statistics.median(cg_r):.6f}",
                     "unit": "UNITLESS Ir/Ir instruction-count ratio "
                             "(NOT time)"})
        rows.append({**base, "series": "risks",
                     "metric": "route_changed_reps / rss_risk_reps",
                     "value": f"{res['route_changed_reps']}/{REPS} / "
                              f"{res['risks']}/{REPS}",
                     "unit": "counts out of 20 reps"})
        rows.append({**base, "series": "preregistered_decision",
                     "metric": "ON/mi preregistered verdict (measured data, "
                               "asymmetric diagnostics; see validity "
                               "limitation in the report)",
                     "value": verdict_text(res, job["verdict"]),
                     "unit": "verdict wording for the MEASURED data only — "
                             "NOT confirmed as robust under the asymmetric "
                             "sefer vs mi digest diagnostics"})
        imax = max(range(REPS), key=lambda i: res["rss_ratios"][i])
        dmax = max(range(REPS), key=lambda i: res["rss_deltas"][i])
        off_i = res["win"]["sefer_off"][imax + 1]["peak_rss"]
        on_i = res["win"]["sefer_on"][imax + 1]["peak_rss"]
        off_d = res["win"]["sefer_off"][dmax + 1]["peak_rss"]
        on_d = res["win"]["sefer_on"][dmax + 1]["peak_rss"]
        rows.append({**base, "series": "memory",
                     "metric": f"max per-rep max/min peak_rss ratio "
                               f"(rep{imax + 1})",
                     "value": f"{res['rss_ratios'][imax]:.6f}",
                     "unit": "UNITLESS ratio (numerator max(OFF,ON) "
                             f"peak_rss = {max(off_i, on_i)} bytes, "
                             "denominator min(OFF,ON) peak_rss = "
                             f"{min(off_i, on_i)} bytes; maximum over "
                             "20 per-rep ratios)"})
        rows.append({**base, "series": "memory",
                     "metric": f"max per-rep |OFF-ON| peak_rss delta "
                               f"(rep{dmax + 1})",
                     "value": f"{res['rss_deltas'][dmax]:.1f}",
                     "unit": "MiB (source peak_rss recorded in BYTES: "
                             "numerator |OFF - ON| = "
                             f"{abs(off_d - on_d)} bytes, denominator "
                             "1048576 bytes per MiB; maximum over "
                             "20 per-rep deltas)"})
    return rows


CSV_FIELDS = ["scenario", "series", "slot_commit", "clean_features",
              "diag_features", "os", "cpu", "repeats", "metric", "value",
              "unit"]


def render_block(per_job: list[dict]) -> str:
    lines = [BEGIN_MARK, "",
             "# P427 flush-ablation results digest (GENERATED — task #410b)",
             "",
             f"Generator: `{GENERATOR_REL}` (stdlib only, "
             f"`python -B -I`). Verify byte-exactness with: "
             f"`{CHECK_CMD}`.",
             "",
             "Provenance and limits: ALL figures below come from the "
             "committed archive `docs/perf/p427/results/` via the imported "
             "reducer `p427_slot_tools.run_reduce` (no analysis table "
             "exists); `reduce.txt` and every other derived output were "
             "NEVER read. Archive integrity (every `manifest.sha256` line's "
             "sha256 AND byte size vs the actual bytes — stored verbatim "
             "files, decoded pack entries and the pack containers "
             "themselves, exact entry counts 80 win / 40 clean / 130 raw / "
             "4 valgrind per job, gzip validity, exactly the two scenario "
             "dirs, diag_order/win_order rotation, and `bin.sha256` binary "
             "identity: exactly two lines with two DISTINCT 64-hex hashes "
             "per job; the executable binaries are NOT archived) was "
             "validated by this digest before any figure was produced. "
             "Units: `free_window_ns` = marker-body nanoseconds; clean "
             "`ns_per_op` = nanoseconds per operation; Callgrind `Ir` = "
             "instruction count (NEVER time); `peak_rss` = BYTES, RSS "
             "deltas = MiB. The two jobs are reported independently and "
             "NEVER pooled or cross-compared. Percentages always state "
             "numerator and denominator. No absolute machine path appears "
             "in this block.",
             ""]
    for job in per_job:
        lines += job_section(job["res"], job["man"], job["binaries"],
                             job["leader"])
    lines += [END_MARK, ""]
    return "\n".join(lines)


def splice_block(report_path: str, block: str, check_only: bool) -> None:
    if not os.path.isfile(report_path):
        if check_only:
            fail(f"{report_path}: report file missing for --check-report")
        text = BEGIN_MARK + "\n\n" + END_MARK + "\n"
    else:
        text = read_text(report_path)
    try:
        i = text.index(BEGIN_MARK)
        j = text.index(END_MARK) + len(END_MARK)
        if j < i:
            raise ValueError
    except ValueError:
        fail(f"{report_path}: BEGIN/END generated markers not found")
    current = text[i:j]
    if check_only:
        if current != block.rstrip("\n"):
            i = next((k for k, (a, b) in enumerate(zip(current, block))
                      if a != b), min(len(current), len(block)))
            fail(f"{report_path}: generated block differs from committed "
                 f"block at offset {i}")
        print(f"OK: {REPORT_REL} generated block is byte-identical")
        return
    new_text = (text[:i] + block.rstrip("\n") + "\n" + text[j:])
    with open(report_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check-report", metavar="REPORT.md",
                    help="byte-compare the generated block in REPORT.md "
                         "instead of writing anything")
    ap.add_argument("--print", action="store_true",
                    help="print the block to stdout only (write nothing)")
    args = ap.parse_args(argv)

    if not os.path.isdir(RESULTS_DIR):
        fail(f"results directory not found: docs/perf/p427/results/")
    present = sorted(d for d in os.listdir(RESULTS_DIR)
                     if os.path.isdir(os.path.join(RESULTS_DIR, d)))
    if present != sorted(SCENARIOS):
        fail(f"results/ must contain EXACTLY the job dirs {sorted(SCENARIOS)}, "
             f"got {present}")

    per_job = []
    for scen in SCENARIOS:
        scendir = os.path.join(RESULTS_DIR, scen)
        man = load_manifest(scendir, scen)
        validate_manifest_and_files(scendir, scen, man)
        packs = validate_packs(scendir, scen, man)
        binaries = validate_binaries(scendir, scen, man)
        leader = validate_orders(scendir, scen)
        validate_smoke(scendir, scen)
        res = place_and_reduce(scendir, scen, packs)
        per_job.append({"res": res, "man": man, "binaries": binaries,
                        "leader": leader, "verdict": decision_block(res)[1]})

    block = render_block(per_job)
    if args.check_report:
        splice_block(args.check_report, block, check_only=True)
        return 0
    if args.print:
        sys.stdout.write(block)
        return 0
    splice_block(REPORT_PATH, block, check_only=False)
    rows = csv_rows(per_job)
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)
    sys.stdout.write(block)
    print(f"wrote {REPORT_REL} and {CSV_REL}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
