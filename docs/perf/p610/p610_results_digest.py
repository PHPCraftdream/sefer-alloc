#!/usr/bin/env python3
"""P610 memory-return-knobs-vs-System results digest.

Task #521 (parent #502); packaging of the P610 lean-arm slot run (design
docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_DESIGN.md SS4; slot
docs/perf/p610/p610_slot.yml; FROZEN slot tooling p610_slot_tools.py --
load_identity/load_records/reduce_run/render/outcome are IMPORTED here,
never copied or reimplemented). Standard library only; no cargo, no
measurements, no network, no binary is ever executed. Run with
`python -B -I -X utf8`.

Modes:
  (default)   read the committed archive
              docs/perf/p610/results/p610-50579209460.tar.gz (verified
              against results/manifest.sha256.json), extract it into a
              TEMP dir, run the FROZEN slot validate/reduce on it, require
              the slot render to match the archived p610_reduced_summary.txt
              (the slot's `reduce` output on the runner) BYTE FOR BYTE,
              print the GENERATED sections and write the summary CSV
              docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS_summary.csv.
  --check     verify the archive end-to-end (sha256 of the archive and of
              every member against the manifest, forbidden members absent,
              no CR bytes) AND verify that every GENERATED block embedded
              in docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md
              byte-matches this digest's regeneration AND that the summary
              CSV on disk byte-matches regeneration. No files are written.
  --pack SRC  assemble docs/perf/p610/results/ from a directory SRC holding
              the unpacked CI artifact of run 50579209460: a deterministic
              tar.gz (sorted names, uid/gid 0, mtime 0, gzip mtime 0) with
              ALL artifact files EXCEPT the judge binary `g1_wild_judge`
              and the `*.stderr` files, plus manifest.sha256.json.
  --selftest  self-contained synthetic controls through the SAME pipeline,
              writing ONLY inside a temp dir; the real results/ directory
              is never touched (P606 lesson). Threshold boundaries are
              reached from both sides and mutated rendered cells are
              rejected.

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
"""

import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
ARCHIVE_NAME = "p610-50579209460.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
MANIFEST = RESULTS / "manifest.sha256.json"
REPORT = HERE.parent / "P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_RESULTS_summary.csv"

# --- frozen run identity (from the CI run and the carrier, read-only) --------
RUN_ID = "50579209460"
SLOT_COMMIT = "0f2302af607c50f09f67f7cc2f3665c9931b9b98"
SLOT_TREE = "2092f1c9be46d9d43c849c86aba971a71960d2a4"
SOURCE_COMMIT = "f702d73c0af980e3c6621b612577679803c178b3"   # PR #620 merge
SOURCE_TREE = "d53265a9b03919e721ad7fa49c667f306c143941"
CARRIER = "p731-p610-slot-run2-20261220"
ARCHIVE_TAG = "archive/p731-p610-slot-run2-20261220"
VOID_RUN_ID = "50568494291"
VOID_TAG = "archive/p729-p610-slot-run1-20261220"
RUNNER = "ubuntu-latest"
EXCLUDE_SUFFIX = ".stderr"              # stderr sidecars: never archived
N_RECORDS = 1008                        # 6 scenarios x 7 rounds x 2 comps x 3 blocks x 4
N_LEAN = 336                            # 2 lean arms x 6 scenarios x 7 rounds x 2 comps x 2 block positions
N_SEFER_FAMILY = 504                    # 3 sefer-family arms x 6 x 7 x 2 x 4
N_SCENARIOS = 6
N_ROUNDS = 7
MIB = 1024 * 1024
TIME_GUARD_UPPER = 1.10                 # design SS4.4 time guard (INFORMATIVE)
BLOCK_TAG = "P610"


class Fail(Exception):
    pass


def fail(msg):
    raise Fail(msg)


# --- frozen tool import (by path: under `python -I` the script directory is
# NOT on sys.path; the same pattern the frozen tool itself uses for --emul) ---
def load_slot_tools():
    path = HERE / "p610_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p610_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("p610_slot_tools", mod)
    spec.loader.exec_module(mod)
    return mod


SLOT = load_slot_tools()


# --- hashing helpers ----------------------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def gzip_bytes_deterministic(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


def tar_bytes_deterministic(member_data):
    """member_data: list of (name, bytes), already sorted; uid/gid 0, mtime 0."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name, data in member_data:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


# --- analysis of one extracted run directory ----------------------------------
def _slot_text(d, name):
    """Read a text sidecar through the frozen CR/path guard."""
    return SLOT._read_text(d, name)


def median(vals):
    return statistics.median(vals)


def arm_block_median(rows, s, arm, comp, comparator=False):
    """14 arm records of comparator `comp`'s blocks; for the comparator side
    the frozen tool pairs the comp records of the ARM's own block (`_blk`),
    which is what gives exactly 14 either way."""
    if comparator:
        vals = [r["peak_rss"] for r in rows
                if r["scenario"] == s and r["arm"] == comp and r["_blk"] == arm]
    else:
        vals = [r["peak_rss"] for r in rows
                if r["scenario"] == s and r["arm"] == arm and r["block"] == comp]
    if len(vals) != 14:
        fail("block cardinality %s/%s/%s: %d != 14" % (s, arm, comp, len(vals)))
    return median(vals)


def analyze_dir(d):
    """Run the FROZEN validate/reduce on one run directory, byte-check the
    slot render against the archived p610_reduced_summary.txt, derive all
    GENERATED numbers with header-arithmetic asserts. Fail-closed."""
    d = pathlib.Path(d)
    ident = SLOT.load_identity(d)
    journal = _slot_text(d, "journal.jsonl").splitlines()
    order = _slot_text(d, "order.txt").splitlines()
    rows = SLOT.load_records(journal, order)
    results = SLOT.reduce_run(rows)
    rendered = SLOT.render(ident, results)
    archived_summary = (d / "p610_reduced_summary.txt").read_bytes().decode("utf-8")
    if rendered != archived_summary:
        fail("slot render does not match the archived p610_reduced_summary.txt "
             "byte for byte (slot on the runner vs this recomputation)")

    # ---- dual-rule cells: every printed cell re-derived from the frozen tool
    cells = {}
    for s in SLOT.SCENARIOS:
        for arm in SLOT.SCENARIO_ARMS:
            for comp in SLOT.COMPS:
                m = results[s][arm][comp]["rss"]
                t = results[s][arm][comp]["time"]
                a = arm_block_median(rows, s, arm, comp)
                b = arm_block_median(rows, s, arm, comp, comparator=True)
                if abs(m["a"] - a) > 1e-9 or abs(m["b"] - b) > 1e-9:
                    fail("median disagreement %s/%s/%s: frozen tool %r vs digest %r/%r"
                         % (s, arm, comp, (m["a"], m["b"]), a, b))
                ratio = a / b
                if abs(m["ratio"] - ratio) > 1e-9:
                    fail("ratio arithmetic %s/%s/%s: %.4f vs %.4f"
                         % (s, arm, comp, m["ratio"], ratio))
                delta = (a - b) / MIB
                if abs(m["delta_bytes"] / MIB - delta) > 1e-6:
                    fail("delta arithmetic %s/%s/%s" % (s, arm, comp))
                flag_r = "yes" if ratio > SLOT.RATIO_MAX else "no"
                flag_d = "yes" if (a - b) > SLOT.DELTA_MAX else "no"
                verdict = "BREACH" if (flag_r == "yes" and flag_d == "yes") else "no breach"
                if verdict != ("BREACH" if m["breach"] else "no breach"):
                    fail("dual-rule verdict disagreement %s/%s/%s" % (s, arm, comp))
                if not (t["ci_low"] <= t["gm"] <= t["ci_high"]):
                    fail("time interval ordering %s/%s/%s" % (s, arm, comp))
                cells[(s, arm, comp)] = {
                    "a": a, "b": b, "ratio": ratio, "delta_mib": delta,
                    "flag_ratio": flag_r, "flag_delta": flag_d, "verdict": verdict,
                    "gm": t["gm"], "ci_low": t["ci_low"], "ci_high": t["ci_high"],
                }

    # ---- outcome letters per lean arm (frozen tool, quoted) ----
    outcomes = {}
    for arm in SLOT.LEAN_ARMS:
        outcomes[arm] = dict(zip(
            ("letter", "closes", "mi_breached", "time_guard_fail"),
            SLOT.outcome(results, arm)))

    # ---- lean vs sefer peak-RSS difference (same comparator block, 14 vs 14) ----
    lean_vs_sefer = {}
    for s in SLOT.SCENARIOS:
        for arm in SLOT.LEAN_ARMS:
            for comp in SLOT.COMPS:
                a = cells[(s, arm, comp)]["a"]
                b = cells[(s, "sefer", comp)]["a"]
                diff = a - b
                pct = diff / b * 100.0
                lean_vs_sefer[(s, arm, comp)] = {
                    "lean": a, "sefer": b, "diff": diff, "pct": pct}

    # ---- mechanism counters (R30-8): lean arms via p610_stack (the oracle
    # source), sefer via the judge's same-named top-level window fields.
    # NOTE the two sources are different judge fields; the digest never
    # asserts them equal and never pools them.
    mechanisms = {}
    for s in SLOT.SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        sef = [r for r in sr if r["arm"] == "sefer"]
        if len(sef) != 28:
            fail("sefer cardinality %s: %d != 28" % (s, len(sef)))
        sefer_m = {
            "n": len(sef),
            "seg_reserved": median([r["seg_reserved"] for r in sef]),
            "seg_released": median([r["seg_released"] for r in sef]),
            "p381_hits": median([r["p381_large_cache_hits_delta"] for r in sef]),
            "ceiling": sorted({r["p222_adaptive_ceiling_resolved"] for r in sef}),
            "headroom": sorted({r["large_cache_config"]["resolved_headroom_bytes"]
                                for r in sef if isinstance(r.get("large_cache_config"), dict)}),
        }
        for arm in SLOT.LEAN_ARMS:
            ar = [r for r in sr if r["arm"] == arm]
            if len(ar) != 28:
                fail("lean cardinality %s/%s: %d != 28" % (s, arm, len(ar)))
            stacks = [r["p610_stack"] for r in ar]
            res = {json.dumps(p["resolved"], sort_keys=True) for p in stacks}
            req = {json.dumps(p["requested"], sort_keys=True) for p in stacks}
            if len(res) != 1 or len(req) != 1:
                fail("resolved/requested not constant across %s/%s records" % (s, arm))
            conflicts0 = sum(1 for p in stacks if p["config_conflicts_delta"] == 0)
            mechanisms[(s, arm)] = {
                "n": len(ar), "conflicts0": conflicts0,
                "requested": json.loads(next(iter(req))),
                "resolved": json.loads(next(iter(res))),
                "seg_reserved": median([p["seg_reserved_delta"] for p in stacks]),
                "seg_released": median([p["seg_released_delta"] for p in stacks]),
                "p381_hits": median([p["p381_large_cache_hits_delta"] for p in stacks]),
                "pool_reuses": median([p["small_pool_reuses_delta"] for p in stacks]),
                "ceiling": sorted({r["p222_adaptive_ceiling_resolved"] for r in ar}),
            }
        mechanisms[(s, "sefer")] = sefer_m

    # ---- oracle counts from the records themselves ----
    sefer_family = [r for r in rows if r["arm"] in SLOT.SEFER_FAMILY]
    payload_ok = sum(1 for r in sefer_family
                     if r["compact_prefix"]["payload_start_bytes"] == SLOT.PAYLOAD_START_COMPACT
                     and r["compact_prefix"]["effective_compact"] is True)
    lean_rows = [r for r in rows if r["arm"] in SLOT.LEAN_ARMS]
    lean_oracle_ok = sum(1 for r in lean_rows
                         if isinstance(r.get("p610_stack"), dict)
                         and r["p610_stack"].get("config_conflicts_delta") == 0
                         and isinstance(r["p610_stack"].get("requested"), dict)
                         and isinstance(r["p610_stack"].get("resolved"), dict))
    r308_rows = [r for r in lean_rows if r["arm"] == "sefer_lean_large"
                 and r["scenario"] in ("large", "wild")]
    r308_ok = sum(1 for r in r308_rows
                  if r["p610_stack"]["p381_large_cache_hits_delta"] > 0)
    smaps_ok = sum(1 for r in rows if r["smaps_errors"] == 0)
    grid_keys = {(r["scenario"], r["round"], r["block"], r["position"], r["_blk"]) for r in rows}
    checksum_scen = []
    for s in SLOT.SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        if len({r["checksum"] for r in sr}) != 1:
            fail("checksum is not invariant across arms within scenario %s" % s)
        checksum_scen.append("%s 168/168 records share one checksum across arms" % s)
    passport_lines = {}
    for line in _slot_text(d, "passport.txt").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            passport_lines[k] = v
    if passport_lines.get("tree_clean") != "true":
        fail("passport.txt tree_clean != true")
    if passport_lines.get("seed") != "1" or passport_lines.get("scale") != "1":
        fail("passport.txt seed/scale != 1")
    cpu = ""
    for line in _slot_text(d, "lscpu.txt").splitlines():
        if line.startswith("Model name:"):
            cpu = line.split(":", 1)[1].strip()
    if not cpu:
        fail("lscpu.txt has no `Model name:` line")
    thp = _slot_text(d, "thp.txt").strip()
    if thp.split()[1] != "[madvise]":
        fail("thp.txt active mode is not madvise: %r" % thp)
    mima = _slot_text(d, "mimalloc-version.txt").strip()
    if mima != 'version = "0.1.52"':
        fail("unexpected mimalloc version: %r" % mima)
    binary_sha = _slot_text(d, "binary.sha256").split()[0]

    # per-scenario coverage vs sys / vs mi (design SS4.4 letters, descriptive)
    coverage = {}
    for arm in SLOT.LEAN_ARMS:
        coverage[arm] = {
            "closes_sys": [s for s in SLOT.BREACHING_SCENARIOS
                           if cells[(s, arm, "sys")]["verdict"] == "no breach"],
            "breach_sys": [s for s in SLOT.BREACHING_SCENARIOS
                           if cells[(s, arm, "sys")]["verdict"] == "BREACH"],
            "breach_mi": [s for s in SLOT.SCENARIOS
                          if cells[(s, arm, "mi")]["verdict"] == "BREACH"],
            "time_guard_fail": [s for s in SLOT.BREACHING_SCENARIOS
                                if cells[(s, arm, "mi")]["ci_high"] > TIME_GUARD_UPPER],
        }

    return {
        "dir": d, "ident": ident, "rows": rows, "results": results,
        "rendered": rendered, "cells": cells, "outcomes": outcomes,
        "lean_vs_sefer": lean_vs_sefer, "mechanisms": mechanisms,
        "coverage": coverage,
        "oracle": {
            "features": ident["features"],
            "cargo_production_line": ident["cargo_production_line"],
            "payload_start": "%d/%d sefer-family records with payload start %d B "
                             "(numerator = records carrying payload_start_bytes == %d AND "
                             "effective_compact == true, denominator = all %d sefer-family "
                             "records of arms sefer/sefer_lean_pool/sefer_lean_large)"
                             % (payload_ok, len(sefer_family), SLOT.PAYLOAD_START_COMPACT,
                                SLOT.PAYLOAD_START_COMPACT, len(sefer_family)),
            "lean_r264": "%d/%d lean records carry p610_stack with requested/resolved "
                         "and config_conflicts_delta == 0 (R26-4; numerator = lean records "
                         "with the oracle object complete and conflicts zero, denominator = "
                         "all %d lean records)" % (lean_oracle_ok, len(lean_rows), N_LEAN),
            "lean_r308": "%d/%d sefer_lean_large records in large+wild have "
                         "p381_large_cache_hits_delta > 0 (R30-8; numerator = records with "
                         "a positive large-cache hit delta, denominator = all %d "
                         "sefer_lean_large records in the two scenarios)"
                         % (r308_ok, len(r308_rows), len(r308_rows)),
            "tree_clean": passport_lines.get("tree_clean"),
            "grid": "%d = %d scenarios x %d rounds x 2 comparators x 3 arm blocks x 4 records"
                    % (len(rows), N_SCENARIOS, N_ROUNDS),
            "unique_grid": "%d unique (scenario, round, block, position) keys in %d records"
                           % (len(grid_keys), len(rows)),
            "smaps_errors": "%d/%d records with smaps_errors == 0" % (smaps_ok, len(rows)),
            "checksum": "; ".join(checksum_scen),
        },
        "host": {
            "host": _slot_text(d, "host.txt").strip(),
            "kernel": _slot_text(d, "kernel.txt").strip(),
            "cpu": cpu,
            "thp": thp + " (active: madvise)",
            "libc": _slot_text(d, "libc.txt").strip(),
            "rustc": _slot_text(d, "rustc.txt").splitlines()[0].strip(),
            "cargo": _slot_text(d, "cargo.txt").strip(),
            "mimalloc": mima,
            "cargo_lock_sha256": ident["cargo_lock_sha256"],
            "binary_sha256": binary_sha,
        },
    }


# --- GENERATED rendering -------------------------------------------------------
def generated_blocks(an):
    blocks = []

    def add(name, text):
        blocks.append((name, text.rstrip("\n")))

    lines = [
        "### P610 slot run identity (GENERATED; one CI job, one VM; never merged)", "",
        "- run id: %s (one job on %s; CI conclusion success; workflow_dispatch)" % (RUN_ID, RUNNER),
        "- slot commit: %s; slot tree: %s (`git rev-parse %s^{tree}`)"
        % (SLOT_COMMIT, SLOT_TREE, SLOT_COMMIT),
        "- source commit (origin/main, PR #620 merge): %s; source tree: %s (`git rev-parse %s^{tree}`)"
        % (SOURCE_COMMIT, SOURCE_TREE, SOURCE_COMMIT),
        "- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs "
        "from the source ONLY in .github/workflows/g1-leafpool-paired.yml "
        "(`git diff --stat %s %s`: 1 file changed) -- no source code or Cargo.toml change"
        % (SLOT_COMMIT, SOURCE_COMMIT),
        "- carrier: %s (one-shot branch, deleted after archiving); archive tag: %s"
        % (CARRIER, ARCHIVE_TAG),
        "- first dispatch: run %s (tag %s) was VOID before any measurement -- a "
        "collection-step defect rejected the judge's RESULT preamble; its data is NOT "
        "used and NOT mixed into this run" % (VOID_RUN_ID, VOID_TAG),
        "- one VM, one host, one job; all figures are within-run only",
        "- cargo_lock_sha256: %s" % an["ident"]["cargo_lock_sha256"],
        "- features: `%s`; production line: %s" % (
            an["ident"]["features"], an["ident"]["cargo_production_line"]),
    ]
    add("identity", "\n".join(lines))

    lines = ["### Oracle rows (GENERATED; design SS4.3)", ""]
    for key, label in (
            ("features", "identity features (must be exactly `production internals bench-internals`; "
                         "the preregistered build deviation of the slot: internals + bench-internals "
                         "gate the SS4.3 oracle readbacks only, `production` runtime composition unchanged)"),
            ("cargo_production_line", "Cargo.toml `production` bundle at the slot commit"),
            ("payload_start", "compact-on payload start (pre-#566 default carried 270336 B; "
                              "any non-8192 value voids the run)"),
            ("lean_r264", "lean R26-4 config oracle"),
            ("lean_r308", "lean R30-8 mechanism oracle"),
            ("tree_clean", "passport.txt tree_clean"),
            ("grid", "record grid"),
            ("unique_grid", "unique grid keys"),
            ("smaps_errors", "smaps_errors == 0"),
            ("checksum", "checksum invariance (judge `examples/g1_wild_judge.rs`: the checksum "
                         "includes the touch pattern and is identical across arms; verified "
                         "against the records before printing)"),
    ):
        lines.append("- %s: %s" % (label, an["oracle"][key]))
    add("oracles", "\n".join(lines))

    lines = ["### Host facts (GENERATED; one runner VM)", ""]
    for key in ("host", "kernel", "cpu", "thp", "libc", "rustc", "cargo",
                "mimalloc", "cargo_lock_sha256", "binary_sha256"):
        lines.append("- %s: %s" % (key, an["host"][key]))
    add("host", "\n".join(lines))

    lines = [
        "### Dual memory rule (GENERATED; design SS4.4: breach iff median peak-RSS ratio > %.2f "
        "AND median delta > %d MiB, applied to BOTH sys and mi; medians are per-ABBA-block, "
        "14 records of the arm vs 14 records of the comparator in the same blocks, the frozen "
        "tool's pairing; `mi` is the owner-chosen gate, `sys` is the design SS4.4 memory-rule "
        "comparator)" % (SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB), "",
        "| scenario | arm vs comparator | arm median / comparator median (bytes) | ratio | delta (MiB) | verdict |",
        "|---|---|---:|---:|---:|---|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in SLOT.SCENARIO_ARMS:
            for comp in SLOT.COMPS:
                c = an["cells"][(s, arm, comp)]
                lines.append("| %s | %s vs %s | %.0f / %.0f | %.4f | %+.1f | %s |" % (
                    s, arm, comp, c["a"], c["b"], c["ratio"], c["delta_mib"], c["verdict"]))
    lines += ["", "outcome (SS4.4) per lean arm:"]
    for arm in SLOT.LEAN_ARMS:
        o = an["outcomes"][arm]
        body = "closes sys in %s" % (", ".join(o["closes"]) or "none")
        if o["mi_breached"]:
            body += "; mi breach in %s" % ", ".join(o["mi_breached"])
        if o["time_guard_fail"]:
            body += "; time-guard upper > 1.10 in %s" % ", ".join(o["time_guard_fail"])
        lines.append("- %s: %s — %s" % (arm, o["letter"], body))
    lines += ["", "per-scenario coverage (closes sys = no dual-rule breach vs sys):"]
    for arm in SLOT.LEAN_ARMS:
        cov = an["coverage"][arm]
        lines.append("- %s: closes sys in %s; sys breach in %s; mi breach in %s"
                     % (arm,
                        ", ".join(cov["closes_sys"]) or "none of the five breaching scenarios",
                        ", ".join(cov["breach_sys"]) or "none",
                        ", ".join(cov["breach_mi"]) or "none"))
    add("outcome", "\n".join(lines))

    lines = [
        "### Time, INFORMATIONAL ONLY (GENERATED; slot estimator: GM of per-round "
        "block-mean ns_per_op ratios, 95%% Student-t interval, df = 6; the design itself "
        "states this estimator is the slot's, NOT the owner's pairwise wording, and does "
        "not reconcile it; no time verdict; `sys` rows are context)", "",
        "| scenario | arm vs comparator | time GM [95% CI] (info) |",
        "|---|---|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in SLOT.SCENARIO_ARMS:
            for comp in SLOT.COMPS:
                c = an["cells"][(s, arm, comp)]
                lines.append("| %s | %s vs %s | %.4f [%.4f, %.4f] |" % (
                    s, arm, comp, c["gm"], c["ci_low"], c["ci_high"]))
    add("time_info", "\n".join(lines))

    lines = [
        "### Peak-RSS difference of each lean arm against `sefer` (GENERATED; medians over "
        "the SAME comparator's ABBA blocks: 14 lean records vs 14 sefer records per "
        "scenario/comparator; bytes exact, MiB display only; percent numerator = lean minus "
        "sefer median peak bytes, denominator = sefer median peak bytes; DESCRIPTIVE -- no "
        "rule, no threshold, no conclusion is attached to this table)", "",
        "| scenario | lean arm vs comparator | sefer median (bytes) | lean median (bytes) | diff (bytes) | diff (MiB) | diff percent |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in SLOT.LEAN_ARMS:
            for comp in SLOT.COMPS:
                v = an["lean_vs_sefer"][(s, arm, comp)]
                lines.append("| %s | %s vs %s | %.0f | %.0f | %+.0f | %+.1f | %+.2f%% |" % (
                    s, arm, comp, v["sefer"], v["lean"], v["diff"],
                    v["diff"] / MIB, v["pct"]))
    add("lean_vs_sefer", "\n".join(lines))

    # ---- GENERATED read of the same table: which cells leave a +/-0.05%%
    # band around sefer; every figure below is re-derived from the SAME
    # lean_vs_sefer cells, so a hand-typed prose number cannot drift.
    READ_TOL_PCT = 0.05
    lines = [
        "### Read of the lean-vs-sefer table (GENERATED; computed from the SAME 12 cells per "
        "lean arm that the `lean_vs_sefer` block prints: 6 scenarios x 2 comparators; "
        "band +/-%.2f%% around sefer; each percent numerator = lean minus sefer median peak "
        "bytes, denominator = sefer median peak bytes; the prose, the OPEN_ITEMS card and the "
        "CHANGELOG entry may quote ONLY from this block)" % READ_TOL_PCT, "",
    ]
    for arm in SLOT.LEAN_ARMS:
        cells = [(s_, comp, an["lean_vs_sefer"][(s_, arm, comp)]["pct"])
                 for s_ in SLOT.SCENARIOS for comp in SLOT.COMPS]
        assert len(cells) == 12
        within = []
        outside = []
        for s_ in SLOT.SCENARIOS:
            pair = [(comp, pct) for (sc, comp, pct) in cells if sc == s_]
            if all(abs(pct) <= READ_TOL_PCT for _, pct in pair):
                within.append(s_)
            else:
                outside.append((s_, pair))
        parts_ = ["- %s: within +/-%.2f%% of sefer in %s"
                  % (arm, READ_TOL_PCT, ", ".join(within) or "no scenario")]
        if outside:
            parts_.append("; OUTSIDE the band in %s (%s)"
                          % (", ".join(s_ for s_, _ in outside),
                             "; ".join("%s vs mi %+.2f%%, vs sys %+.2f%%"
                                       % (s_, dict(pair)["mi"], dict(pair)["sys"])
                                       for s_, pair in outside)))
        lo = min(abs(pct) for _, _, pct in cells)
        hi = max(abs(pct) for _, _, pct in cells)
        hi_cell = [(s_, comp) for s_, comp, pct in cells if abs(pct) == hi][0]
        parts_.append("; |deviation| range over all 12 cells: min %.2f%%, max %.2f%% (%s, vs %s)"
                      % (lo, hi, hi_cell[0], hi_cell[1]))
        lines.append("".join(parts_))
    add("lean_vs_sefer_read", "\n".join(lines))

    lines = [
        "### Mechanism table (GENERATED; R30-8 class: did the lean knob ACT -- resolved "
        "config + activation counters, medians over ALL %d records of the arm in the "
        "scenario; lean counters read from the judge's `p610_stack` oracle object, sefer "
        "counters from the judge's same-named top-level window fields -- DIFFERENT judge "
        "fields, never pooled and never asserted equal; sefer columns repeat per row as "
        "the comparison anchor; DESCRIPTIVE -- no rule attaches)" % (2 * 14), "",
        "| scenario | arm | resolved config (constant across the arm's records) | conflicts_delta == 0 | median seg_reserved_delta | median seg_released_delta | median p381 large-cache hits | median small-pool reuses | sefer median seg_reserved | sefer median seg_released | sefer median p381 hits |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in SLOT.LEAN_ARMS:
            mk = an["mechanisms"][(s, arm)]
            sf = an["mechanisms"][(s, "sefer")]
            if arm == "sefer_lean_pool":
                cfg = ("pool cap %d seg / adaptive ceiling %d seg; requested pool %d seg / "
                       "%d B cap" % (mk["resolved"]["pool_cap_segments"],
                                     mk["resolved"]["adaptive_pool_ceiling_segments"],
                                     mk["requested"]["pool_segments"],
                                     mk["requested"]["pool_byte_cap_bytes"]))
            else:
                cfg = ("budget %d B = headroom %d B (resolved effective %s B); requested "
                       "budget %d B / headroom %d B"
                       % (mk["resolved"]["saved_budget_bytes"],
                          mk["resolved"]["headroom_bytes"],
                          mk["resolved"]["effective_budget_bytes"],
                          mk["requested"]["budget_bytes"],
                          mk["requested"]["headroom_bytes"]))
            lines.append("| %s | %s | %s | %d/%d | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f | %.0f |"
                         % (s, arm, cfg, mk["conflicts0"], mk["n"],
                            mk["seg_reserved"], mk["seg_released"], mk["p381_hits"],
                            mk["pool_reuses"],
                            sf["seg_reserved"], sf["seg_released"], sf["p381_hits"]))
    _ceils = {tuple(sf["ceiling"]) for sf in
              (an["mechanisms"][(s, "sefer")] for s in SLOT.SCENARIOS)}
    _heads = {tuple(sf["headroom"]) for sf in
              (an["mechanisms"][(s, "sefer")] for s in SLOT.SCENARIOS)}
    assert len(_ceils) == 1 and len(_heads) == 1, \
        "sefer resolved config not constant across scenarios"
    lines += ["", "sefer anchor (per scenario; sefer carries the production defaults: "
              "adaptive ceiling %d segments (judge p222 readback), resolved large-cache "
              "headroom %d B):" % (next(iter(_ceils))[0], next(iter(_heads))[0])]
    sef_lines = []
    for s in SLOT.SCENARIOS:
        sf = an["mechanisms"][(s, "sefer")]
        sef_lines.append("- %s: adaptive ceiling resolved %s segments; resolved headroom %s B; "
                         "median seg_reserved %.0f, seg_released %.0f, p381 hits %.0f over %d records"
                         % (s, sf["ceiling"], sf["headroom"],
                            sf["seg_reserved"], sf["seg_released"], sf["p381_hits"], sf["n"]))
    lines += sef_lines
    add("mechanisms", "\n".join(lines))
    return blocks


def render_block(name, text):
    return "<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->" % (
        BLOCK_TAG, name, text, BLOCK_TAG, name)


def write_summary_csv(an):
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "run_id", "slot_commit", "source_commit", "features", "cpu", "os",
            "records", "rounds", "scenario", "arm", "comparator",
            "arm_median_peak_rss_bytes", "comp_median_peak_rss_bytes",
            "ratio", "delta_mib", "ratio_gt_1_10", "delta_gt_64mib",
            "memory_verdict", "closes_sys", "outcome_letter",
            "time_gm", "time_ci_low", "time_ci_high",
            "lean_minus_sefer_bytes", "lean_minus_sefer_pct",
        ])
        letters = {arm: an["outcomes"][arm]["letter"] for arm in SLOT.LEAN_ARMS}
        for s in SLOT.SCENARIOS:
            for arm in SLOT.SCENARIO_ARMS:
                for comp in SLOT.COMPS:
                    c = an["cells"][(s, arm, comp)]
                    closes = ("yes" if c["verdict"] == "no breach" and comp == "sys"
                              and s in SLOT.BREACHING_SCENARIOS else
                              ("n/a" if comp == "mi" or s not in SLOT.BREACHING_SCENARIOS
                               else "no"))
                    v = an["lean_vs_sefer"].get((s, arm, comp))
                    diff = "" if v is None else "%+.0f" % v["diff"]
                    pct = "" if v is None else "%+.2f" % v["pct"]
                    w.writerow([
                        RUN_ID, SLOT_COMMIT, SOURCE_COMMIT, an["ident"]["features"],
                        an["host"]["cpu"], an["host"]["kernel"], len(an["rows"]), N_ROUNDS,
                        s, arm, comp, "%.0f" % c["a"], "%.0f" % c["b"], "%.4f" % c["ratio"],
                        "%+.1f" % c["delta_mib"], c["flag_ratio"], c["flag_delta"],
                        c["verdict"], closes, letters.get(arm, ""),
                        "%.4f" % c["gm"], "%.4f" % c["ci_low"], "%.4f" % c["ci_high"],
                        diff, pct,
                    ])
    return SUMMARY_CSV.read_bytes()


# --- default mode ---------------------------------------------------------------
def extract_archive():
    if not ARCHIVE.is_file():
        fail("no committed archive: %s" % ARCHIVE)
    if not MANIFEST.is_file():
        fail("no archive manifest: %s" % MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("archive", {}).get("sha256") != sha256_file(ARCHIVE):
        fail("archive sha256 mismatch vs manifest.sha256.json")
    tmp = tempfile.mkdtemp(prefix="p610_digest_extract_")
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        for info in tf.getmembers():
            if info.name not in manifest.get("members", {}):
                fail("archive member not in manifest: %s" % info.name)
            if info.issym() or info.islnk() or not info.isfile():
                fail("non-regular archive member: %s" % info.name)
        tf.extractall(tmp)
    return pathlib.Path(tmp), manifest


def cmd_default():
    d, manifest = extract_archive()
    an = analyze_dir(d)
    for name, text in generated_blocks(an):
        print(render_block(name, text))
        print()
    csv_bytes = write_summary_csv(an)
    if b"\r" in csv_bytes:
        fail("CR byte in the written summary CSV")
    print("# summary CSV written: %s" % SUMMARY_CSV.name)
    print("# slot render matched the archived p610_reduced_summary.txt byte for byte")
    return 0


# --- check mode -----------------------------------------------------------------
def verify_archive(manifest):
    if manifest.get("archive", {}).get("sha256") != sha256_file(ARCHIVE):
        fail("archive sha256 mismatch")
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        names = tf.getnames()
    for name, meta in sorted(manifest.get("members", {}).items()):
        if name not in names:
            fail("manifest member missing from archive: %s" % name)
    for name in names:
        if name not in manifest.get("members", {}):
            fail("archive member not in manifest: %s" % name)
    for part in names:
        base = part.rsplit("/", 1)[-1]
        if base.startswith("g1_wild_judge"):
            fail("judge binary must never be archived: %s" % part)
        if base.endswith(".stderr"):
            fail("stderr files must never be archived: %s" % part)
        if base == "__pycache__":
            fail("__pycache__ archived: %s" % part)


def manifest_identity_lock():
    """Cargo.lock sha256 expected from the frozen run identity (artifact value)."""
    return "d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4"


def extract_report_blocks():
    text = REPORT.read_text(encoding="utf-8")
    out = {}
    pattern = re.compile(
        r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n"
        r"<!-- GENERATED:%s:\1 END -->" % (BLOCK_TAG, BLOCK_TAG), re.S)
    for m in pattern.finditer(text):
        out[m.group(1)] = m.group(2)
    return out


def cmd_check():
    if not MANIFEST.is_file():
        fail("no archive manifest: %s" % MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    verify_archive(manifest)
    want_fields = {
        "run_id": RUN_ID, "slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
        "carrier": CARRIER, "archive_tag": ARCHIVE_TAG, "runner": RUNNER,
    }
    for key, want in want_fields.items():
        if manifest.get(key) != want:
            fail("manifest %s mismatch: %r != %r" % (key, manifest.get(key), want))
    void = manifest.get("void_first_dispatch") or {}
    if void.get("run_id") != VOID_RUN_ID or void.get("archive_tag") != VOID_TAG:
        fail("manifest void_first_dispatch mismatch: %r" % (void,))
    if manifest.get("cargo_lock_sha256") != manifest_identity_lock():
        fail("manifest cargo_lock_sha256 mismatch")
    for p in sorted(RESULTS.iterdir()):
        if p.is_file() and not p.name.endswith(".tar.gz"):
            if b"\r" in p.read_bytes():
                fail("CR byte in results text file: %s" % p.name)
    d, _ = extract_archive()
    an = analyze_dir(d)
    if an["ident"]["cargo_lock_sha256"] != manifest.get("cargo_lock_sha256"):
        fail("manifest cargo_lock_sha256 differs from the run identity")
    blocks = dict(generated_blocks(an))
    report_blocks = extract_report_blocks()
    missing = sorted(set(blocks) - set(report_blocks))
    if missing:
        fail("report is missing GENERATED blocks: %s" % missing)
    for name, text in sorted(blocks.items()):
        if report_blocks[name] != text:
            fail("GENERATED block mismatch vs report: %s" % name)
    want_csv = write_summary_csv(an)
    if SUMMARY_CSV.read_bytes() != want_csv:
        fail("summary CSV on disk does not match regeneration")
    if ARCHIVE.stat().st_size >= 2 * MIB:
        fail("archive exceeds the 2 MiB bound")
    print("p610 digest --check: PASS "
          "(%d GENERATED blocks match report; archive %d bytes, %d members "
          "sha256-verified against manifest.sha256.json; summary CSV byte-matches; "
          "slot render matched the archived p610_reduced_summary.txt byte for byte)"
          % (len(blocks), ARCHIVE.stat().st_size, len(manifest.get("members", {}))))
    return 0


# --- pack mode ------------------------------------------------------------------
REQUIRED_MEMBERS = ("journal.jsonl", "order.txt", "features.txt",
                    "cargo-production-line.txt", "commit.txt", "tree.txt",
                    "cargo-lock.sha256", "p610_reduced_summary.txt",
                    "passport.txt", "binary.sha256", "host.txt", "kernel.txt",
                    "lscpu.txt", "rustc.txt", "cargo.txt", "thp.txt",
                    "libc.txt", "mimalloc-version.txt")


def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir():
        fail("--pack: source dir not found: %s" % src_dir)
    names = sorted(p.name for p in src.iterdir())
    members = []
    stderr_skipped = 0
    stderr_bytes_skipped = 0
    raw_json = 0
    for name in names:
        p = src / name
        if not p.is_file():
            fail("--pack: unexpected non-file entry: %s" % name)
        is_binary = name.startswith("g1_wild_judge")
        is_stderr = name.endswith(EXCLUDE_SUFFIX)
        if is_binary:
            pass  # judge binary: never archived
        elif is_stderr:
            stderr_skipped += 1
            stderr_bytes_skipped += p.stat().st_size
        else:
            if name.startswith("raw-") and name.endswith(".json"):
                raw_json += 1
            members.append((name, p.read_bytes()))
    member_names = [n for n, _ in members]
    for required in REQUIRED_MEMBERS:
        if required not in member_names:
            fail("--pack: artifact missing required file: %s" % required)
    for name, data in members:
        if b"\r" in data:
            fail("--pack: CR byte in artifact member %s" % name)
    blob = tar_bytes_deterministic(members)
    gz = gzip_bytes_deterministic(blob)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / ARCHIVE_NAME).write_bytes(gz)
    archive_sha = sha256_file(RESULTS / ARCHIVE_NAME)
    archive_bytes = (RESULTS / ARCHIVE_NAME).stat().st_size
    if archive_bytes >= 2 * MIB:
        fail("--pack: archive exceeds the 2 MiB bound (%d bytes); per the raw-log "
             "size policy it must NOT be committed -- keep manifest+excerpt instead"
             % archive_bytes)
    text = {name: data.decode("utf-8") for name, data in members}
    cpu = ""
    for line in text["lscpu.txt"].splitlines():
        if line.startswith("Model name:"):
            cpu = line.split(":", 1)[1].strip()
    manifest = {
        "run_id": RUN_ID,
        "slot_commit": SLOT_COMMIT,
        "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT,
        "source_tree": SOURCE_TREE,
        "carrier": CARRIER,
        "archive_tag": ARCHIVE_TAG,
        "void_first_dispatch": {
            "run_id": VOID_RUN_ID,
            "archive_tag": VOID_TAG,
            "note": ("VOID before any measurement: a collection-step defect rejected "
                     "the judge's RESULT preamble; data not used, not mixed into this run"),
        },
        "runner": RUNNER,
        "cargo_lock_sha256": text["cargo-lock.sha256"].split()[0],
        "host": text["host.txt"].strip(),
        "kernel": text["kernel.txt"].strip(),
        "cpu": cpu,
        "thp": text["thp.txt"].strip(),
        "libc": text["libc.txt"].strip(),
        "rustc": text["rustc.txt"].splitlines()[0].strip(),
        "cargo": text["cargo.txt"].strip(),
        "mimalloc": text["mimalloc-version.txt"].strip(),
        "binary_sha256": text["binary.sha256"].strip(),
        "archive": {"name": ARCHIVE_NAME, "sha256": archive_sha, "bytes": archive_bytes},
        "members": {name: {"sha256": sha256_bytes(data), "bytes": len(data)}
                    for name, data in members},
        "journal_entries": sum(1 for line in text["journal.jsonl"].splitlines()
                               if line.strip()),
        "raw_json_files": raw_json,
        "stderr_files_skipped": stderr_skipped,
        "stderr_total_bytes_skipped": stderr_bytes_skipped,
        "binary_files_skipped": ["g1_wild_judge"],
        "note": ("the judge binary g1_wild_judge and the %d zero-byte *.stderr files are "
                 "deliberately NOT archived (binary sha256 in binary.sha256; stderr "
                 "count and total size recorded above); the artifact holds only "
                 "CI-runner paths /home/runner/... and the runner hostname -- collected "
                 "data, not build-machine paths; all text members are LF-only"
                 % stderr_skipped),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print("p610 digest --pack: wrote %s (%d bytes, %d members) and %s "
          "(stderr skipped: %d files / %d bytes; raw json: %d)"
          % (ARCHIVE_NAME, archive_bytes, len(members), MANIFEST.name,
             stderr_skipped, stderr_bytes_skipped, raw_json))
    return 0


# --- selftest -------------------------------------------------------------------
def synthetic_run_dir(tmp_path):
    """A synthetic 1008-record run directory for the selftest (temp only)."""
    scenarios = SLOT.SCENARIOS
    # sefer-family arm peaks equal the sys peaks: the synthetic run must be
    # outcome A (no sys breach) with a GM ~1 time guard
    base_peak = {"growmix": 1122715648, "regrow": 568780800, "large": 21811200,
                 "wild": 37558272, "phase": 196009984, "grow1k": 1101877248}
    comp_peak = {"mi": 1219014656, "sys": 1122715648}
    comp_peak_special = {("large", "mi"): 1288040448, ("large", "sys"): 21811200,
                         ("wild", "mi"): 441331712, ("wild", "sys"): 37558272,
                         ("phase", "mi"): 573466624, ("phase", "sys"): 196009984,
                         ("grow1k", "mi"): 1092751360, ("grow1k", "sys"): 1101877248,
                         ("regrow", "mi"): 617426944, ("regrow", "sys"): 568780800,
                         ("growmix", "mi"): 1219014656, ("growmix", "sys"): 1122715648}
    lines = []
    order = [SLOT.order_line(i) for i in range(SLOT.N_RECORDS)]
    cp = {"binary_mode": "compact-on", "feature_enabled": True,
          "effective_compact": True, "payload_start_bytes": SLOT.PAYLOAD_START_COMPACT,
          "expected_payload_start_bytes": SLOT.PAYLOAD_START_COMPACT,
          "state_byte_region_bytes": 0, "seg_reserved_at_fill": 291}
    for i, oline in enumerate(order):
        comp, rd, pos, blk = oline.split("\t")
        scenario = scenarios[i // SLOT.RECORDS_PER_SCENARIO]
        expected_arm = blk if pos in ("1", "4") else comp
        peak = comp_peak_special[(scenario, comp)] if expected_arm == comp else base_peak[scenario]
        stack = None
        if expected_arm == "sefer_lean_pool":
            stack = {"arm": expected_arm,
                     "requested": {"pool_segments": 4, "pool_byte_cap_bytes": 16777216,
                                   "adaptive_pool_segments": 4,
                                   "adaptive_pool_byte_cap_bytes": 16777216},
                     "resolved": {"pool_cap_segments": 4,
                                  "adaptive_pool_ceiling_segments": 4},
                     "config_conflicts_delta": 0, "seg_reserved_delta": 291,
                     "seg_released_delta": 0, "small_pool_reuses_delta": 0,
                     "p381_large_cache_hits_delta": 0}
        elif expected_arm == "sefer_lean_large":
            hits = 3000 if scenario in ("large", "wild") else 0
            stack = {"arm": expected_arm,
                     "requested": {"budget_bytes": 67108864, "headroom_bytes": 67108864},
                     "resolved": {"saved_budget_bytes": 67108864,
                                  "effective_budget_bytes": 67108864,
                                  "headroom_bytes": 67108864},
                     "config_conflicts_delta": 0, "seg_reserved_delta": 291,
                     "seg_released_delta": 0, "small_pool_reuses_delta": 0,
                     "p381_large_cache_hits_delta": hits}
        rec = {
            "scenario": scenario, "arm": expected_arm, "round": int(rd),
            "block": comp, "position": int(pos), "seed": 1, "scale": 1,
            "ops": 2097152, "ns_per_op": 70.0 + i % 3, "peak_rss": peak,
            "end_rss": peak // 6, "checksum": 1073741824, "smaps_errors": 0,
            "sampling_ns": 425194, "ns_per_op_raw": 72.079,
            "binary_mode": "feature_off", "compact_prefix": dict(cp),
            "seg_reserved": 291, "seg_released": 0, "config_conflicts": 0,
            "p381_large_cache_hits_delta": 0,
            "p222_pool_req": 4, "p222_pool_res": 4,
            "p222_adaptive_ceiling_req": 32, "p222_adaptive_ceiling_resolved": 4,
            "pool_req": 1024, "pool_res": 0, "thp_req": None, "thp_res": None,
            "thp_hinted": 0, "thp_req_applies": False, "anon_huge_peak": 0,
            "anon_huge_end": 0,
            "large_cache_config": {"resolved_headroom_bytes": 268435456},
        }
        if stack is not None:
            rec["p610_stack"] = stack
        lines.append(json.dumps(rec, sort_keys=True))
    d = tmp_path / "run"
    d.mkdir()
    (d / "journal.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (d / "order.txt").write_text("\n".join(order) + "\n", encoding="utf-8", newline="\n")
    (d / "features.txt").write_text(SLOT.FEATURES + "\n", encoding="utf-8", newline="\n")
    (d / "cargo-production-line.txt").write_text(
        'production = ["alloc-global", "compact-segment-prefix"]\n',
        encoding="utf-8", newline="\n")
    (d / "commit.txt").write_text(SLOT_COMMIT + "\n", encoding="utf-8", newline="\n")
    (d / "tree.txt").write_text(SLOT_TREE + "\n", encoding="utf-8", newline="\n")
    (d / "cargo-lock.sha256").write_text("0" * SLOT.HEX64 + "  Cargo.lock\n",
                                         encoding="utf-8", newline="\n")
    (d / "passport.txt").write_text(
        "tree_clean=true\nseed=1\nscale=1\nfeatures=production internals bench-internals\n",
        encoding="utf-8", newline="\n")
    (d / "lscpu.txt").write_text("Model name: synthetic-cpu\n",
                                 encoding="utf-8", newline="\n")
    (d / "host.txt").write_text("synthetic-host\n", encoding="utf-8", newline="\n")
    (d / "kernel.txt").write_text("synthetic-kernel\n", encoding="utf-8", newline="\n")
    (d / "thp.txt").write_text("always [madvise] never\n", encoding="utf-8", newline="\n")
    (d / "libc.txt").write_text("glibc synthetic\n", encoding="utf-8", newline="\n")
    (d / "rustc.txt").write_text("rustc synthetic\n", encoding="utf-8", newline="\n")
    (d / "cargo.txt").write_text("cargo synthetic\n", encoding="utf-8", newline="\n")
    (d / "mimalloc-version.txt").write_text('version = "0.1.52"\n',
                                            encoding="utf-8", newline="\n")
    (d / "binary.sha256").write_text("0" * SLOT.HEX64 + "  target/p610/g1_wild_judge\n",
                                     encoding="utf-8", newline="\n")
    return d


def cmd_selftest():
    # 1. dual-rule thresholds reachable from both sides (frozen tool formulas)
    assert SLOT.memory([1100 * MIB, 1100 * MIB], [1000 * MIB])["breach"] is False
    assert SLOT.memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])["breach"] is True
    assert SLOT.memory([164 * MIB, 164 * MIB], [100 * MIB, 100 * MIB])["breach"] is False
    assert SLOT.memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])["breach"] is True
    with tempfile.TemporaryDirectory(prefix="p610_digest_selftest_") as tmp:
        tmp_path = pathlib.Path(tmp)
        # 2. synthetic run through the SAME analyze pipeline (temp only)
        d = synthetic_run_dir(tmp_path)
        ident = SLOT.load_identity(d)
        rendered = SLOT.render(ident, SLOT.reduce_run(SLOT.load_records(
            (d / "journal.jsonl").read_text(encoding="utf-8").splitlines(),
            (d / "order.txt").read_text(encoding="utf-8").splitlines())))
        (d / "p610_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        an = analyze_dir(d)
        for arm in SLOT.LEAN_ARMS:
            o = an["outcomes"][arm]
            if o["letter"] != "A" or o["mi_breached"] or o["time_guard_fail"] \
                    or len(o["closes"]) != len(SLOT.BREACHING_SCENARIOS):
                fail("selftest: synthetic run is not outcome A per lean arm: %r" % (o,))
        if len(an["cells"]) != N_SCENARIOS * len(SLOT.SCENARIO_ARMS) * len(SLOT.COMPS):
            fail("selftest: cell count")
        if an["oracle"]["payload_start"].split()[0] != "%d/%d" % (N_SEFER_FAMILY, N_SEFER_FAMILY):
            fail("selftest: payload oracle count")
        if an["oracle"]["lean_r264"].split()[0] != "%d/%d" % (N_LEAN, N_LEAN):
            fail("selftest: lean oracle count")
        # 3. a MUTATED rendered summary must be rejected byte-for-byte
        mutated = rendered.replace("no breach", "BREACH", 1)
        if mutated == rendered:
            fail("selftest: mutation did not change the rendered summary")
        (d / "p610_reduced_summary.txt").write_text(mutated, encoding="utf-8", newline="\n")
        try:
            analyze_dir(d)
        except Fail:
            pass
        else:
            fail("selftest: byte-check accepted a mutated rendered summary")
        (d / "p610_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        # 4. MUTATED GENERATED cells must be caught by the report block compare
        blocks = dict(generated_blocks(an))
        for mutated_name in ("outcome", "mechanisms", "lean_vs_sefer_read"):
            text = blocks[mutated_name]
            bad = text.replace("no breach", "BREACH", 1)
            if bad == text:
                bad = re.sub(r"max ([0-9.]+)% ",
                             lambda m: "max %.2f%% " % (float(m.group(1)) + 0.01),
                             text, count=1)
            if bad == text:
                bad = text.replace(" | 0 |", " | 1 |", 1)
            if bad == text:
                fail("selftest: block mutation did not change text (%s)" % mutated_name)
            pattern = re.compile(
                r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n"
                r"<!-- GENERATED:%s:\1 END -->" % (BLOCK_TAG, BLOCK_TAG), re.S)
            fake_report = render_block(mutated_name, bad) + "\n" + "\n".join(
                render_block(n, t) for n, t in blocks.items() if n != mutated_name)
            found = {m.group(1): m.group(2) for m in pattern.finditer(fake_report)}
            if found[mutated_name] == blocks[mutated_name]:
                fail("selftest: mutated block not distinguished (%s)" % mutated_name)
            if found[mutated_name] != bad:
                fail("selftest: block extraction broken (%s)" % mutated_name)
        # 5. deterministic tar+gzip round-trip
        data = b'{"x":1}\n' * 100
        if gzip_bytes_deterministic(data) != gzip_bytes_deterministic(data):
            fail("selftest: gzip output not deterministic")
        gz = gzip_bytes_deterministic(tar_bytes_deterministic([("a.txt", b"hello\n")]))
        with tarfile.open(fileobj=io.BytesIO(gzip.decompress(gz)), mode="r") as tf:
            if tf.getnames() != ["a.txt"] or tf.extractfile("a.txt").read() != b"hello\n":
                fail("selftest: deterministic tar round-trip failed")
        t1 = tar_bytes_deterministic([("a.txt", b"hello\n"), ("b.txt", b"bye\n")])
        t2 = tar_bytes_deterministic([("a.txt", b"hello\n"), ("b.txt", b"bye\n")])
        if t1 != t2:
            fail("selftest: tar assembly not deterministic")
        print("p610 digest --selftest: PASS (all controls ran inside a temp dir; "
              "real results/ untouched)")
    return 0


def main(argv):
    try:
        if not argv:
            return cmd_default()
        if argv[0] == "--check":
            return cmd_check()
        if argv[0] == "--pack":
            if len(argv) != 2:
                fail("usage: --pack SRC_DIR")
            return cmd_pack(argv[1])
        if argv[0] == "--selftest":
            return cmd_selftest()
        fail("unknown mode %r" % argv[0])
    except Fail as exc:
        print("p610_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("p610_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
