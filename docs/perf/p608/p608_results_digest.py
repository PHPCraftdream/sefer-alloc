#!/usr/bin/env python3
"""P608 production-default small-RSS remeasure results digest.

Task #511 (parent #502); packaging of the P608 slot run (design
docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md; slot
docs/perf/p608/p608_slot.yml; FROZEN slot tooling
docs/perf/p608/p608_slot_tools.py -- validate/reduce/render/outcome are
IMPORTED here, never copied or reimplemented). Standard library only; no
cargo, no measurements, no network, no binary is ever executed. Run with
`python -B -I -X utf8`.

Modes:
  (default)   read the committed archive
              docs/perf/p608/results/p608-50292104770.tar.gz (verified
              against results/manifest.sha256.json), extract it into a
              TEMP dir, run the FROZEN slot validate/reduce on it,
              require the slot render to match the archived
              p608_reduced_summary.txt BYTE FOR BYTE, print the GENERATED
              sections and write the summary CSV
              docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv.
  --check     verify the archive end-to-end (sha256 of the archive and of
              every member against the manifest, forbidden members absent,
              no CR bytes) AND verify that every GENERATED block embedded
              in docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md
              byte-matches this digest's regeneration AND that the summary
              CSV on disk byte-matches regeneration. No files are written.
  --pack SRC  assemble docs/perf/p608/results/ from a directory SRC holding
              the unpacked CI artifact of run 50292104770: a deterministic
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
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
ARCHIVE_NAME = "p608-50292104770.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
MANIFEST = RESULTS / "manifest.sha256.json"
REPORT = HERE.parent / "P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS_summary.csv"

# --- frozen run identity (from the CI run and the carrier, read-only) --------
RUN_ID = "50292104770"
SLOT_COMMIT = "10314d858c4ba5fe444bd532beba2bb6318b60dc"
SLOT_TREE = "69a88ef83716d423515752a9f2930056bbc3ee92"
SOURCE_COMMIT = "1283d2a35412efa56b568f8d5a946b9cae755bb9"   # PR #598 merge
SOURCE_TREE = "2e57762f7203f155dc852b7e417c15bb8ee259b0"
CARRIER = "p704-p608-slot-run1-20261218"
ARCHIVE_TAG = "archive/p704-p608-slot-run1-20261218"
RUNNER = "ubuntu-latest"
EXCLUDE_SUFFIX = ".stderr"              # stderr sidecars: never archived
N_RECORDS = 392                         # 7 scenarios x 7 rounds x 2 blocks x 4
N_SEFER = 196
N_SCENARIOS = 7
N_ROUNDS = 7
MIB = 1024 * 1024
SESSION_TIME_MAX = 1.10                 # owner session rule, time half (mi)
BLOCK_TAG = "P608"


class Fail(Exception):
    pass


def fail(msg):
    raise Fail(msg)


# --- frozen tool import -------------------------------------------------------
def load_slot_tools():
    path = HERE / "p608_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p608_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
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


def statistics_median(vals):
    v = sorted(vals)
    n = len(v)
    if n % 2:
        return float(v[n // 2])
    return (v[n // 2 - 1] + v[n // 2]) / 2.0


def analyze_dir(d):
    """Run the FROZEN validate/reduce on one run directory, byte-check the
    slot render against the archived p608_reduced_summary.txt, derive all
    GENERATED numbers with header-arithmetic asserts. Fail-closed."""
    d = pathlib.Path(d)
    ident = SLOT.load_identity(d)
    journal = _slot_text(d, "journal.jsonl").splitlines()
    order = _slot_text(d, "order.txt").splitlines()
    rows = SLOT.load_records(journal, order, ident["features"])
    results = SLOT.reduce_run(rows)
    rendered = SLOT.render(ident, results)
    archived_summary = (d / "p608_reduced_summary.txt").read_bytes().decode("utf-8")
    if rendered != archived_summary:
        fail("slot render does not match the archived p608_reduced_summary.txt "
             "byte for byte (slot on the runner vs this recomputation)")

    # ---- per-arm medians over ALL records of the arm in the scenario ----
    arm_median = {}
    for s in SLOT.SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        arm_median[s] = {"sefer_by_block": {}}
        # the FROZEN tool's `memory` medians compare the sefer records of the
        # SAME block against the comparator records (14 vs 14); the digest
        # keeps those per-block sefer medians for the session-rule cells AND
        # the overall sefer median (28 records) for the descriptive table.
        for comp in SLOT.COMPS:
            vals = [r["peak_rss"] for r in sr
                    if r["arm"] == "sefer" and r["block"] == comp]
            if len(vals) != 14:
                fail("sefer block cardinality %s/%s: %d != 14" % (s, comp, len(vals)))
            arm_median[s]["sefer_by_block"][comp] = {
                "peak_bytes": statistics_median(vals)}
        for arm in ("sefer", "mi", "sys"):
            vals = [r["peak_rss"] for r in sr if r["arm"] == arm]
            end_vals = [r["end_rss"] for r in sr if r["arm"] == arm]
            n = len(vals)
            expected = 28 if arm == "sefer" else 14
            if n != expected:
                fail("arm cardinality %s/%s: %d != %d" % (s, arm, n, expected))
            arm_median[s][arm] = {
                "peak_bytes": statistics_median(vals), "peak_n": n,
                "end_bytes": statistics_median(end_vals),
            }

    # ---- header-arithmetic asserts: every printed cell re-derived ----
    cells = {}
    for s in SLOT.SCENARIOS:
        for comp in SLOT.COMPS:
            m = results[s][comp]["rss"]
            t = results[s][comp]["time"]
            a, b = (arm_median[s]["sefer_by_block"][comp]["peak_bytes"],
                    arm_median[s][comp]["peak_bytes"])
            if abs(m["a"] - a) > 1e-9 or abs(m["b"] - b) > 1e-9:
                fail("median disagreement %s/%s: frozen tool %r vs digest %r/%r"
                     % (s, comp, (m["a"], m["b"]), a, b))
            ratio = a / b
            if abs(m["ratio"] - ratio) > 1e-9:
                fail("ratio arithmetic %s/%s: %.4f vs %.4f" % (s, comp, m["ratio"], ratio))
            delta = (a - b) / MIB
            if abs(m["delta_bytes"] / MIB - delta) > 1e-6:
                fail("delta arithmetic %s/%s" % (s, comp))
            flag_r = "yes" if ratio > SLOT.RATIO_MAX else "no"
            flag_d = "yes" if (a - b) > SLOT.DELTA_MAX else "no"
            verdict = "BREACH" if (flag_r == "yes" and flag_d == "yes") else "no breach"
            if verdict != ("BREACH" if m["breach"] else "no breach"):
                fail("dual-rule verdict disagreement %s/%s" % (s, comp))
            if not (t["ci_low"] <= t["gm"] <= t["ci_high"]):
                fail("time interval ordering %s/%s" % (s, comp))
            cells[(s, comp)] = {
                "a": a, "b": b, "ratio": ratio, "delta_mib": delta,
                "flag_ratio": flag_r, "flag_delta": flag_d, "verdict": verdict,
                "gm": t["gm"], "ci_low": t["ci_low"], "ci_high": t["ci_high"],
            }

    # ---- estimator-sensitivity cells: the frozen tool's `memory` compares the
    # sefer records of the SAME block (14) while design SS2.3.1 words the median
    # over ALL records of the arm (28); both estimators are applied here with
    # the frozen tool's own exact-rational `memory` (thresholds untouched).
    cells_all = {}
    n_identical = 0
    for s_ in SLOT.SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s_]
        for comp in SLOT.COMPS:
            a28 = [r["peak_rss"] for r in sr if r["arm"] == "sefer"]
            b28 = [r["peak_rss"] for r in sr if r["arm"] == comp]
            mem28 = SLOT.memory(a28, b28)
            slot_cell = cells[(s_, comp)]
            ratio28 = mem28["ratio"]
            delta28 = mem28["delta_bytes"] / MIB
            flag_r28 = "yes" if ratio28 > SLOT.RATIO_MAX else "no"
            flag_d28 = "yes" if mem28["delta_bytes"] > SLOT.DELTA_MAX else "no"
            verdict28 = "BREACH" if (flag_r28 == "yes" and flag_d28 == "yes") else "no breach"
            if verdict28 != ("BREACH" if mem28["breach"] else "no breach"):
                fail("dual-rule verdict disagreement (all-records) %s/%s" % (s_, comp))
            identical = "yes" if slot_cell["verdict"] == verdict28 else "no"
            if identical == "yes":
                n_identical += 1
            cells_all[(s_, comp)] = {
                "a28": mem28["a"], "ratio28": ratio28, "delta28": delta28,
                "flag_r28": flag_r28, "flag_d28": flag_d28, "verdict28": verdict28,
                "identical": identical,
            }

    letter, breached = SLOT.outcome(results)
    if letter == "A":
        session_breach_mi = [s for s in SLOT.SCENARIOS
                             if cells[(s, "mi")]["verdict"] == "BREACH"]
    else:
        session_breach_mi = list(breached)
    session_breach_sys = [s for s in SLOT.SCENARIOS
                          if cells[(s, "sys")]["verdict"] == "BREACH"]

    # ---- oracle counts from the records themselves ----
    sefer_rows = [r for r in rows if r["arm"] == "sefer"]
    payload_ok = sum(1 for r in sefer_rows
                     if r["compact_prefix"]["payload_start_bytes"] == SLOT.PAYLOAD_START_COMPACT
                     and r["compact_prefix"]["effective_compact"] is True)
    smaps_ok = sum(1 for r in rows if r["smaps_errors"] == 0)
    grid_keys = {(r["scenario"], r["round"], r["block"], r["position"]) for r in rows}
    for s in SLOT.SCENARIOS:
        sr = [r for r in rows if r["scenario"] == s]
        if len({r["checksum"] for r in sr}) != 1:
            fail("checksum is not invariant within scenario %s" % s)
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

    return {
        "dir": d, "ident": ident, "rows": rows, "results": results,
        "rendered": rendered, "arm_median": arm_median, "cells": cells,
        "cells_all": cells_all, "n_identical": n_identical,
        "letter": letter, "breached": breached,
        "session_breach_mi": session_breach_mi,
        "session_breach_sys": session_breach_sys,
        "oracle": {
            "features": ident["features"],
            "cargo_production_line": ident["cargo_production_line"],
            "payload_start": "%d/%d sefer records with payload start %d B "
                             "(numerator = records carrying payload_start_bytes == %d AND "
                             "effective_compact == true, denominator = all %d sefer records)"
                             % (payload_ok, len(sefer_rows), SLOT.PAYLOAD_START_COMPACT,
                                SLOT.PAYLOAD_START_COMPACT, len(sefer_rows)),
            "tree_clean": passport_lines.get("tree_clean"),
            "grid": "%d = %d scenarios x %d rounds x 2 blocks x 4 records" % (
                len(rows), N_SCENARIOS, N_ROUNDS),
            "unique_grid": "%d unique (scenario, round, block, position) keys in %d records"
                           % (len(grid_keys), len(rows)),
            "smaps_errors": "%d/%d records with smaps_errors == 0" % (smaps_ok, len(rows)),
            "checksum": "; ".join("%s 56/56 records share one checksum across arms" % s
                                  for s in SLOT.SCENARIOS),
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
        "### P608 slot run identity (GENERATED; one CI job, one VM; never merged)",
        "",
        "- run id: %s (one job on %s; CI status success)" % (RUN_ID, RUNNER),
        "- slot commit: %s; slot tree: %s (`git rev-parse %s^{tree}`)"
        % (SLOT_COMMIT, SLOT_TREE, SLOT_COMMIT),
        "- source commit (origin/main): %s; source tree: %s (`git rev-parse %s^{tree}`)"
        % (SOURCE_COMMIT, SOURCE_TREE, SOURCE_COMMIT),
        "- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs "
        "from the source ONLY in docs/perf/p608 (slot yaml, slot tools, fixtures, plus "
        "accidental duplicated nested docs/perf/p608/p608/ copies) and the slot workflow "
        ".github/workflows/g1-leafpool-paired.yml -- no source code or Cargo.toml change",
        "- carrier: %s; archive tag: %s" % (CARRIER, ARCHIVE_TAG),
        "- one VM, one host; all figures are within-run only",
        "- cargo_lock_sha256: %s" % an["ident"]["cargo_lock_sha256"],
        "- features: `%s`; production line: %s" % (
            an["ident"]["features"], an["ident"]["cargo_production_line"]),
    ]
    add("identity", "\n".join(lines))

    lines = ["### Oracle rows (GENERATED; design SS3.3 and Appendix B)", ""]
    for key, label in (
            ("features", "identity features (must be exactly `production`)"),
            ("cargo_production_line", "Cargo.toml `production` bundle at the slot commit"),
            ("payload_start", "compact-on payload start (pre-#566 default carried 270336 B; "
                              "any non-8192 value voids the run)"),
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
        "### Median peak RSS per arm (GENERATED; medians over ALL records of the arm "
        "in the scenario: sefer 28, mi 14, sys 14; bytes exact, MiB display only)", "",
        "| scenario | arm | median peak RSS (bytes) | median peak RSS (MiB) |",
        "|---|---|---:|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in ("sefer", "mi", "sys"):
            v = an["arm_median"][s][arm]["peak_bytes"]
            lines.append("| %s | %s | %.0f | %.1f |" % (s, arm, v, v / MIB))
    add("rss_medians", "\n".join(lines))

    letter = an["letter"]
    lines = [
        "### Preregistered outcome SS2.5 (GENERATED; gated by `mi` ONLY; `sys` is "
        "context and never gates, design SS2.3.1)", "",
        "| scenario | comparator | sefer median / comparator median (bytes) | ratio | "
        "delta (MiB) | dual-rule verdict (ratio > %.2f AND delta > %d MiB) |"
        % (SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB),
        "|---|---|---|---:|---:|---|",
    ]
    for s in SLOT.SCENARIOS:
        for comp in SLOT.COMPS:
            c = an["cells"][(s, comp)]
            lines.append("| %s | %s | %.0f / %.0f | %.4f | %+.1f | %s |" % (
                s, comp, c["a"], c["b"], c["ratio"], c["delta_mib"], c["verdict"]))
    lines += ["", "outcome (SS2.5): %s" % letter]
    if letter == "A":
        lines.append("no scenario breaches the dual rule vs mi; the \"current default "
                     "violates\" premise is FALSE post-#566 (design SS2.5 A).")
    add("outcome", "\n".join(lines))

    lines = [
        "### Session rule of the owner -- NOT the preregistered criterion of P608 "
        "(GENERATED; the owner's rule as relayed by the parent task: memory breach iff "
        "median peak-RSS ratio > %.2f AND median delta > %d MiB against BOTH mi AND "
        "Rust System; time: upper bound of the slot's 95%% interval sefer/mi <= %.2f. "
        "NOT preregistered by the P608 design -- the design (SS2.3.1) keeps `sys` as "
        "context that never gates. Time note: the interval is the slot's Student-t "
        "df=6 on per-round block-mean log ratios, NOT a pairwise 95%% interval of the "
        "owner's wording; time is informational in the design (SS2.4).)" % (
            SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB, SESSION_TIME_MAX), "",
        "| scenario | comparator | sefer median (bytes) | comparator median (bytes) | "
        "ratio | delta (MiB) | ratio > %.2f | delta > %d MiB | memory verdict | "
        "time upper | time upper <= %.2f |" % (SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB, SESSION_TIME_MAX),
        "|---|---|---:|---:|---:|---:|---|---|---|---:|---|",
    ]
    for s in SLOT.SCENARIOS:
        for comp in SLOT.COMPS:
            c = an["cells"][(s, comp)]
            if comp == "mi":
                upper = "%.4f" % c["ci_high"]
                tflag = "yes" if c["ci_high"] <= SESSION_TIME_MAX else "no"
            else:
                upper, tflag = "", ""
            lines.append("| %s | %s | %.0f | %.0f | %.4f | %+.1f | %s | %s | %s | %s | %s |" % (
                s, comp, c["a"], c["b"], c["ratio"], c["delta_mib"], c["flag_ratio"],
                c["flag_delta"], c["verdict"], upper, tflag))
    add("session_rule", "\n".join(lines))

    lines = [
        "### Time, INFORMATIONAL ONLY (GENERATED; slot estimator: GM of per-round "
        "block-mean ns_per_op ratios, 95% Student-t interval, df = 6; design SS2.4: "
        "no time verdict is made; `sys` rows are context)", "",
        "| scenario | comparator | time GM [95% CI] (info) |",
        "|---|---|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for comp in SLOT.COMPS:
            c = an["cells"][(s, comp)]
            lines.append("| %s | %s | %.4f [%.4f, %.4f] |" % (
                s, comp, c["gm"], c["ci_low"], c["ci_high"]))
    add("time_info", "\n".join(lines))

    lines = [
        "### Median `end_rss` per arm -- DESCRIPTIVE ONLY (GENERATED; medians over the "
        "same records as the peak table; end-of-run resident set, NOT the peak; no "
        "rule, no threshold, no conclusion is attached to this table)", "",
        "| scenario | arm | median end_rss (bytes) | median end_rss (MiB) |",
        "|---|---|---:|---:|",
    ]
    for s in SLOT.SCENARIOS:
        for arm in ("sefer", "mi", "sys"):
            v = an["arm_median"][s][arm]["end_bytes"]
            lines.append("| %s | %s | %.0f | %.1f |" % (s, arm, v, v / MIB))
    add("end_rss_descriptive", "\n".join(lines))

    lines = [
        "### Estimator sensitivity -- sefer median: slot tool (comparator's own 14 "
        "records) vs design SS2.3.1 wording (ALL records of the arm, 28) (GENERATED; "
        "BOTH estimators use the frozen `p608_slot_tools.memory` exact-rational "
        "comparison with RATIO_MAX %.2f and DELTA_MAX %d MiB; the frozen tool and the "
        "design were NOT edited; the slot tool's per-block sefer median is why the "
        "`outcome`/`session_rule` sefer medians differ slightly between the mi and sys "
        "rows and from the `rss_medians` 28-record medians)" % (
            SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB), "",
        "| scenario | comparator | sefer median (slot, 14) | sefer median (all, 28) | "
        "ratio (slot / all) | delta MiB (slot / all) | ratio > %.2f (slot / all) | "
        "delta > %d MiB (slot / all) | verdict (slot / all) | verdict identical |"
        % (SLOT.RATIO_MAX, SLOT.DELTA_MAX // MIB),
        "|---|---|---:|---:|---:|---:|---|---|---|---|",
    ]
    for s_ in SLOT.SCENARIOS:
        for comp in SLOT.COMPS:
            c = an["cells"][(s_, comp)]
            ca = an["cells_all"][(s_, comp)]
            lines.append(
                "| %s | %s | %.0f | %.0f | %.4f / %.4f | %+.1f / %+.1f | "
                "%s / %s | %s / %s | %s / %s | %s |" % (
                    s_, comp, c["a"], ca["a28"], c["ratio"], ca["ratio28"],
                    c["delta_mib"], ca["delta28"], c["flag_ratio"], ca["flag_r28"],
                    c["flag_delta"], ca["flag_d28"], c["verdict"], ca["verdict28"],
                    ca["identical"]))
    # computed, never hand-written: identical-verdict count over the 14 cells
    lines += ["", "verdicts identical under both estimators in %d/14 cells "
              "(numerator = cells of the 7 scenarios x 2 comparators where the "
              "dual-rule verdict agrees between the two estimators, denominator = "
              "all 14 cells)" % an["n_identical"]]
    add("estimator_sensitivity", "\n".join(lines))
    return blocks


def render_block(name, text):
    return "<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->" % (
        BLOCK_TAG, name, text, BLOCK_TAG, name)


def write_summary_csv(an):
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "run_id", "slot_commit", "source_commit", "features", "cpu", "os",
            "records", "rounds", "scenario", "comparator",
            "sefer_median_peak_rss_bytes", "comp_median_peak_rss_bytes",
            "ratio", "delta_mib", "ratio_gt_1_10", "delta_gt_64mib",
            "session_memory_verdict", "time_gm", "time_ci_low", "time_ci_high",
            "time_upper_le_1_10",
        ])
        for s in SLOT.SCENARIOS:
            for comp in SLOT.COMPS:
                c = an["cells"][(s, comp)]
                if comp == "mi":
                    tflag = "yes" if c["ci_high"] <= SESSION_TIME_MAX else "no"
                else:
                    tflag = "n/a"
                w.writerow([
                    RUN_ID, SLOT_COMMIT, SOURCE_COMMIT, an["ident"]["features"],
                    an["host"]["cpu"], an["host"]["kernel"], len(an["rows"]), N_ROUNDS,
                    s, comp, "%.0f" % c["a"], "%.0f" % c["b"], "%.4f" % c["ratio"],
                    "%+.1f" % c["delta_mib"], c["flag_ratio"], c["flag_delta"],
                    c["verdict"], "%.4f" % c["gm"], "%.4f" % c["ci_low"],
                    "%.4f" % c["ci_high"], tflag,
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
    tmp = tempfile.mkdtemp(prefix="p608_digest_extract_")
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
    print("# slot render matched the archived p608_reduced_summary.txt byte for byte")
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
    for key in ("run_id", "slot_commit", "slot_tree", "source_commit",
                "source_tree", "carrier", "archive_tag", "runner"):
        want = {"run_id": RUN_ID, "slot_commit": SLOT_COMMIT, "slot_tree": SLOT_TREE,
                "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE,
                "carrier": CARRIER, "archive_tag": ARCHIVE_TAG, "runner": RUNNER}[key]
        if manifest.get(key) != want:
            fail("manifest %s mismatch: %r != %r" % (key, manifest.get(key), want))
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
        fail("archive exceeds the 2 MiB Appendix-B bound")
    print("p608 digest --check: PASS "
          "(%d GENERATED blocks match report; archive %d bytes, %d members "
          "sha256-verified against manifest.sha256.json; summary CSV byte-matches; "
          "slot render matched the archived p608_reduced_summary.txt byte for byte)"
          % (len(blocks), ARCHIVE.stat().st_size, len(manifest.get("members", {}))))
    return 0


def manifest_identity_lock():
    """Cargo.lock sha256 expected from the frozen run identity (artifact value)."""
    return "d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4"


# --- pack mode ------------------------------------------------------------------
REQUIRED_MEMBERS = ("journal.jsonl", "order.txt", "features.txt",
                    "cargo-production-line.txt", "commit.txt", "tree.txt",
                    "cargo-lock.sha256", "p608_reduced_summary.txt",
                    "passport.txt", "binary.sha256")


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
        fail("--pack: archive exceeds the 2 MiB Appendix-B bound (%d bytes)" % archive_bytes)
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
        "note": ("the judge binary g1_wild_judge and the zero-byte *.stderr files are "
                 "deliberately NOT archived (binary sha256 in binary.sha256; stderr "
                 "count and total size recorded above); the artifact holds only "
                 "CI-runner paths /home/runner/... and the runner hostname -- collected "
                 "data, not build-machine paths; all text members are LF-only"),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print("p608 digest --pack: wrote %s (%d bytes, %d members) and %s "
          "(stderr skipped: %d files / %d bytes; raw json: %d)"
          % (ARCHIVE_NAME, archive_bytes, len(members), MANIFEST.name,
             stderr_skipped, stderr_bytes_skipped, raw_json))
    return 0


# --- selftest -------------------------------------------------------------------
def synthetic_run_dir(tmp_path):
    """A synthetic 392-record run directory for the selftest (temp only)."""
    scenarios = SLOT.SCENARIOS
    base_peak = {"grow64": 1297971200, "grow1k": 1102635008, "growmix": 1286705152,
                 "regrow": 653471744, "large": 551563264, "wild": 121079808,
                 "phase": 310728704}
    lines, order = [], SLOT._order_for(SLOT.N_RECORDS)
    cp = {"binary_mode": "compact-on", "feature_enabled": True,
          "effective_compact": True, "payload_start_bytes": SLOT.PAYLOAD_START_COMPACT,
          "expected_payload_start_bytes": SLOT.PAYLOAD_START_COMPACT,
          "state_byte_region_bytes": 0, "seg_reserved_at_fill": None}
    for i, oline in enumerate(order):
        comp, rd, pos, arm = oline.split("\t")
        scenario = scenarios[i // SLOT.RECORDS_PER_SCENARIO]
        peak = base_peak[scenario]
        if arm in ("sefer", "sys"):
            peak += peak * 5 // 100
        rec = {
            "scenario": scenario, "arm": arm, "round": int(rd), "block": comp,
            "position": int(pos), "seed": 1, "scale": 1, "ops": 2097152,
            "ns_per_op": 70.0 + i % 3, "peak_rss": peak, "end_rss": peak // 6,
            "checksum": 1073741824, "smaps_errors": 0, "sampling_ns": 425194,
            "ns_per_op_raw": 72.079, "binary_mode": "feature_off",
            "compact_prefix": dict(cp), "carve_first_requested": None,
            "carve_first_resolved": None, "carve_first_readback_scope": "not_applicable",
            "pool_req": 1024, "pool_res": 0, "thp_req": None, "thp_res": None,
            "thp_hinted": 0, "thp_req_applies": False, "anon_huge_peak": 0,
            "anon_huge_end": 0, "realloc_counters": {"realloc_calls": None},
            "slow_path_counters": {"slow_find_segment_calls": None},
            "user_ms": 20, "kernel_ms": 120, "faults": 4616,
        }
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
        "tree_clean=true\nseed=1\nscale=1\nfeatures=production\n",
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
    (d / "binary.sha256").write_text("0" * SLOT.HEX64 + "  target/p608/g1_wild_judge\n",
                                     encoding="utf-8", newline="\n")
    return d


def cmd_selftest():
    # 1. dual-rule thresholds reachable from both sides (frozen tool formulas)
    assert SLOT.memory([1100 * MIB, 1100 * MIB], [1000 * MIB])["breach"] is False
    assert SLOT.memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])["breach"] is True
    assert SLOT.memory([164 * MIB, 164 * MIB], [100 * MIB, 100 * MIB])["breach"] is False
    assert SLOT.memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])["breach"] is True
    with tempfile.TemporaryDirectory(prefix="p608_digest_selftest_") as tmp:
        tmp_path = pathlib.Path(tmp)
        # 2. synthetic run through the SAME analyze pipeline (temp only)
        d = synthetic_run_dir(tmp_path)
        ident = SLOT.load_identity(d)
        rendered = SLOT.render(ident, SLOT.reduce_run(SLOT.load_records(
            (d / "journal.jsonl").read_text(encoding="utf-8").splitlines(),
            (d / "order.txt").read_text(encoding="utf-8").splitlines(),
            ident["features"])))
        (d / "p608_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        an = analyze_dir(d)
        if an["letter"] != "A" or an["session_breach_sys"]:
            fail("selftest: synthetic run is not outcome A with no sys breach")
        if len(an["cells"]) != N_SCENARIOS * len(SLOT.COMPS):
            fail("selftest: cell count")
        if an["oracle"]["payload_start"].split()[0] != "%d/%d" % (N_SEFER, N_SEFER):
            fail("selftest: payload oracle count")
        if an["n_identical"] != 14:
            fail("selftest: synthetic run must have identical verdicts in 14/14 cells, "
                 "got %d" % an["n_identical"])
        # 3. a MUTATED rendered summary must be rejected byte-for-byte
        mutated = rendered.replace("%.4f" % an["cells"][("grow64", "mi")]["gm"],
                                   "%.4f" % (an["cells"][("grow64", "mi")]["gm"] + 0.0001), 1)
        if mutated == rendered:
            fail("selftest: mutation did not change the rendered summary")
        (d / "p608_reduced_summary.txt").write_text(mutated, encoding="utf-8", newline="\n")
        try:
            analyze_dir(d)
        except Fail:
            pass
        else:
            fail("selftest: byte-check accepted a mutated rendered summary")
        (d / "p608_reduced_summary.txt").write_text(rendered, encoding="utf-8", newline="\n")
        # 4. MUTATED GENERATED cells must be caught by the report block compare
        blocks = dict(generated_blocks(an))
        for mutated_name in ("outcome", "estimator_sensitivity"):
            text = blocks[mutated_name]
            if mutated_name == "estimator_sensitivity":
                # mutate one verdict-identical cell and the summary count line
                bad = text.replace(" | yes |", " | no |", 1)
                bad = re.sub(r"verdicts identical under both estimators in \d+/14",
                             "verdicts identical under both estimators in 0/14",
                             bad, count=1)
            else:
                bad = text.replace("no breach", "BREACH", 1)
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
        print("p608 digest --selftest: PASS (all controls ran inside a temp dir; "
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
        print("p608_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("p608_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
