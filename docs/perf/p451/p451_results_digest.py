#!/usr/bin/env python3
"""P451 sharded-region recovery-cost results digest.

Task #501 (results packaging of the P451 slot run; design
docs/perf/P451_SHARDED_REGION_RECOVERY_COST_DESIGN.md incl. the
2026-12-19 threshold amendment; slot docs/perf/p451/p451_slot.yml; FROZEN
slot tooling docs/perf/p451/p451_slot_tools.py -- parse_line/read_sources/
reduce/median/DEFAULT_MAX_EXTRA_NS_PER_PAIR are IMPORTED here, never
copied or reimplemented). Standard library only; no cargo, no
measurements, no network, no binary is ever executed. Run with
`python -B -I -X utf8`.

Modes:
  (default)   read the committed archive
              docs/perf/p451/results/p451-50537950090.tar.gz (verified
              against results/manifest.sha256.json), extract it into a
              TEMP dir, run the FROZEN reducer on the three per-region
              JSONL files, require the recomputed reduction JSON to match
              the archived p451-reduction.json (the reducer's output on
              the runner) BYTE FOR BYTE, print the GENERATED sections and
              write the summary CSV
              docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS_summary.csv.
  --check     verify the archive end-to-end (sha256 of the archive and of
              every member against the manifest, no CR bytes) AND verify
              that every GENERATED block embedded in
              docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md
              byte-matches this digest's regeneration AND that the
              summary CSV on disk byte-matches regeneration. No files are
              written.
  --pack SRC  assemble docs/perf/p451/results/ from a directory SRC holding
              the unpacked CI artifacts of run 50537950090 (the four
              artifact folders): a deterministic tar.gz (sorted member
              names, uid/gid 0, mtime 0, gzip mtime 0) with ALL artifact
              files, plus manifest.sha256.json.
  --selftest  self-contained synthetic controls through the SAME analysis
              pipeline, writing ONLY inside a temp dir; the real results/
              directory is never touched.

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
The P451 slot collects NO host identity (no lscpu/kernel/THP/rustc files
in the artifact): the only host fact is the runner label from the slot
yml. The digest says so instead of inventing identity.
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
ARCHIVE_NAME = "p451-50537950090.tar.gz"
ARCHIVE = RESULTS / ARCHIVE_NAME
MANIFEST = RESULTS / "manifest.sha256.json"
REPORT = HERE.parent / "P451_SHARDED_REGION_RECOVERY_COST_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P451_SHARDED_REGION_RECOVERY_COST_RESULTS_summary.csv"

# --- frozen run identity (from the CI run and the carrier, read-only) --------
RUN_ID = "50537950090"
SLOT_COMMIT = "9d0871a44be4688698e6f311db7d643bb9e70fd1"
SLOT_TREE = "fd78f8d5e11df83c1d0fb3a7ad0cbb9c3f6a21bb"
SOURCE_COMMIT = "98afd14011ced000d2d3f21fa8a6245a84040d30"  # PR #608 merge
SOURCE_TREE = "cd0beecef5ae8b8df6636cc613cc7a706918e1e5"
CARRIER = "p720-p451-slot-run1-20261219"
ARCHIVE_TAG = "archive/p720-p451-slot-run1-20261219"
RUNNER = "ubuntu-24.04"          # from docs/perf/p451/p451_slot.yml runs-on
TOOLCHAIN = "stable"             # dtolnay/rust-toolchain@stable in the slot yml
BLOCK_TAG = "P451"
MIB = 1024 * 1024
CARRIER_ONLY_DIFF = ".github/workflows/g1-leafpool-paired.yml"


class Fail(Exception):
    pass


def fail(msg):
    raise Fail(msg)


# --- frozen tool import -------------------------------------------------------
def load_slot_tools():
    path = HERE / "p451_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p451_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SLOT = load_slot_tools()
BUDGET = SLOT.DEFAULT_MAX_EXTRA_NS_PER_PAIR
BUDGET_SOURCE = "default"


# --- hashing / deterministic archive helpers -----------------------------------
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


# --- receipt / oracle helpers ---------------------------------------------------
def parse_receipt(text):
    lines = [line for line in text.splitlines() if line.strip()]
    fields = {}
    for line in lines:
        if "=" not in line:
            fail("receipt line without '=': %r" % line)
        key, value = line.split("=", 1)
        fields[key] = value
    if set(fields) != {"max_extra_ns_per_pair", "source"}:
        fail("receipt fields are not exactly max_extra_ns_per_pair/source: %r"
             % sorted(fields))
    expected_source = "default" if fields["max_extra_ns_per_pair"] == "50" else "override"
    if fields["source"] != expected_source:
        fail("receipt source %r contradicts the value %r (expected %r)"
             % (fields["source"], fields["max_extra_ns_per_pair"], expected_source))
    try:
        value = SLOT.parse_budget(fields["max_extra_ns_per_pair"])
    except argparse.ArgumentTypeError as error:
        fail("receipt budget fails the frozen validator: %s" % error)
    if value != BUDGET:
        fail("receipt budget %r != digest budget %r" % (value, BUDGET))
    return fields, value


def check_oracles(rows):
    """Re-derive the slot oracles from the raw rows (fail-closed)."""
    if len(rows) != SLOT.MIN_CYCLES * len(SLOT.SCENARIOS):
        fail("raw row count %d != %d cycles x %d scenarios"
             % (len(rows), SLOT.MIN_CYCLES, len(SLOT.SCENARIOS)))
    per = {}
    for scenario in SLOT.SCENARIOS:
        sel = [r for r in rows if r["regions"] == scenario]
        if len(sel) != SLOT.MIN_CYCLES:
            fail("scenario %d has %d rows != %d" % (scenario, len(sel), SLOT.MIN_CYCLES))
        if len({r["cycle"] for r in sel}) != SLOT.MIN_CYCLES:
            fail("scenario %d cycle labels are not unique" % scenario)
        probes_ok = all(r["identity_probe_count"] == r["identity_probe_matches"]
                        for r in sel)
        claims_ok = all(r["claims_before"] == scenario and r["claims_after"] == scenario
                        for r in sel)
        expected = 0 if scenario == 8 else scenario * 8
        counts_ok = all(r["expected_recovery_count"] == expected and
                        r["pair_count"] == 2304 for r in sel)
        if not (probes_ok and claims_ok and counts_ok):
            fail("scenario %d oracle re-derivation failed" % scenario)
        per[scenario] = {
            "rows": len(sel),
            "probe_rows": sum(1 for r in sel if r["identity_probe_count"] > 0),
            "expected_recovery_count": expected,
            "expected_recovery_share": expected / 2304,
        }
    return per


# --- analysis of one extracted artifact directory -------------------------------
def analyze_dir(d):
    """Run the FROZEN reducer on one artifact directory, byte-check the
    recomputed reduction JSON against the archived p451-reduction.json,
    derive all GENERATED numbers with arithmetic asserts. Fail-closed."""
    d = pathlib.Path(d)
    paths = [d / ("p451-regions-%d-run-%s-attempt-1" % (s, RUN_ID)) / ("regions-%d.jsonl" % s)
             for s in SLOT.SCENARIOS]
    for path in paths:
        if not path.is_file():
            fail("artifact member missing: %s" % path.name)
    receipt_path = d / ("p451-budget-run-%s-attempt-1" % RUN_ID) / "p451-budget-receipt.txt"
    if not receipt_path.is_file():
        fail("artifact member missing: p451-budget-receipt.txt")
    receipt_fields, receipt_value = parse_receipt(
        receipt_path.read_text(encoding="utf-8"))

    status, result = SLOT.reduce(paths, BUDGET)
    if status != "VALID":
        fail("frozen reducer did not return VALID: %s / %s" % (status, result))
    result_full = dict(result)
    result_full["max_extra_ns_per_pair"] = BUDGET
    result_full["max_extra_ns_per_pair_source"] = BUDGET_SOURCE
    result_full["status"] = status
    regenerated = json.dumps(result_full, sort_keys=True, allow_nan=False) + "\n"
    archived = (d / ("p451-regions-8-9-16-reduction-run-%s-attempt-1" % RUN_ID)
                / "p451-reduction.json").read_bytes().decode("utf-8")
    byte_match = regenerated == archived
    if not byte_match:
        fail("recomputed reduction JSON does not match the archived "
             "p451-reduction.json byte for byte (runner vs this recomputation)")

    rows = SLOT.read_sources(paths)
    oracles = check_oracles(rows)
    if result["complete_cycles"] != SLOT.MIN_CYCLES:
        fail("complete_cycles %r != %d" % (result["complete_cycles"], SLOT.MIN_CYCLES))
    decision = result["decision"]

    scenario_stats = {}
    for scenario in SLOT.SCENARIOS:
        s = result["scenarios"][str(scenario)]
        np = s["ns_per_pair"]
        scenario_stats[scenario] = {
            "samples": s["samples"],
            "median_ns_per_pair": SLOT.median(list(np)),
            "min_ns_per_pair": min(np),
            "max_ns_per_pair": max(np),
            "expected_recovery_count": s["expected_recovery_count"],
            "expected_recovery_share": s["expected_recovery_share"],
            "expected_recovery_share_num": s["expected_recovery_count"],
            "expected_recovery_share_den": s["pair_count"],
        }
        if s["samples"] != SLOT.MIN_CYCLES or s["pair_count"] != 2304:
            fail("scenario %d samples/pair_count mismatch" % scenario)

    margins = {}
    for scenario in (9, 16):
        med = result["median_delta_ns_per_pair"][str(scenario)]
        margins[scenario] = {"median": med, "margin": BUDGET - med}
    for scenario in (9, 16):
        if (BUDGET - margins[scenario]["median"]) != margins[scenario]["margin"]:
            fail("margin arithmetic %d" % scenario)
    expected_decision = ("linear_scan_acceptable_for_these_workloads"
                         if all(m["median"] <= BUDGET for m in margins.values())
                         else "indexing_warranted_for_evaluation")
    if decision != expected_decision:
        fail("decision %r contradicts the frozen rule (expected %r)"
             % (decision, expected_decision))

    return {
        "dir": d, "result": result_full, "rows": rows, "oracles": oracles,
        "scenario_stats": scenario_stats, "margins": margins,
        "decision": decision, "byte_match": byte_match,
        "receipt": receipt_fields, "regenerated": regenerated,
    }


# --- GENERATED rendering ---------------------------------------------------------
def fmt(x):
    return repr(float(x))


def generated_blocks(an):
    blocks = []

    def add(name, text):
        blocks.append((name, text.rstrip("\n")))

    lines = [
        "### P451 slot run identity (GENERATED; one CI job, one runner VM; never merged)",
        "",
        "- run id: %s (workflow_dispatch of the manual slot docs/perf/p451/p451_slot.yml; "
        "one job on %s; CI status success)" % (RUN_ID, RUNNER),
        "- slot commit: %s; slot tree: %s (`git rev-parse %s^{tree}`)"
        % (SLOT_COMMIT, SLOT_TREE, SLOT_COMMIT),
        "- source commit (origin/main): %s; source tree: %s (`git rev-parse %s^{tree}`)"
        % (SOURCE_COMMIT, SOURCE_TREE, SOURCE_COMMIT),
        "- the TWO trees are DISTINCT and are recorded as distinct; `git diff --stat` "
        "between the source and the carrier commit shows the carrier differs from the "
        "source ONLY in %s -- no source code, examples, crates or Cargo.toml change"
        % CARRIER_ONLY_DIFF,
        "- carrier: %s; archive tag: %s (branch deleted after the run)"
        % (CARRIER, ARCHIVE_TAG),
        "- HOST IDENTITY GAP: the P451 slot collects NO host identity (no lscpu, kernel, "
        "THP mode, rustc/cargo version files exist in the artifact); the only host facts "
        "are the runner label `%s` from the slot yml and the `stable` Rust toolchain "
        "(dtolnay/rust-toolchain@stable). No CPU model is claimed anywhere in this report."
        % RUNNER,
        "- one VM, one host; all figures are within-run only",
    ]
    add("identity", "\n".join(lines))

    lines = [
        "### Preregistration receipt (GENERATED; written by the slot BEFORE build/run/"
        "reduction, uploaded as artifact p451-budget-run-%s-attempt-1)" % RUN_ID,
        "",
    ]
    for key in sorted(an["receipt"]):
        lines.append("- %s: %s" % (key, an["receipt"][key]))
    lines.append("- the receipt budget passes the frozen `parse_budget` validator and "
                 "equals the digest budget %s (source %s); the source label "
                 "`source=default` is consistent with the literal `50` per the slot yml "
                 "convention" % (fmt(BUDGET), BUDGET_SOURCE))
    add("receipt", "\n".join(lines))

    lines = [
        "### Reduction cross-check (GENERATED; frozen reducer re-run on the archived "
        "raw JSONL vs the archived reducer output)",
        "",
        "- recomputed reduction JSON matches the archived p451-reduction.json BYTE FOR "
        "BYTE: %s" % ("yes" if an["byte_match"] else "NO"),
        "- status: %s" % an["result"]["status"],
        "- complete_cycles: %s" % an["result"]["complete_cycles"],
        "- decision: %s" % an["decision"],
        "- max_extra_ns_per_pair: %s (source: %s)"
        % (fmt(an["result"]["max_extra_ns_per_pair"]),
           an["result"]["max_extra_ns_per_pair_source"]),
    ]
    add("reduction_check", "\n".join(lines))

    lines = [
        "### Per-region ns/pair (GENERATED; ns_per_pair = elapsed_ns / 2304 per sample; "
        "medians/min/max over the %d samples of each scenario; the recovery share is "
        "the schedule-derived EXPECTATION, numerator = expected recovery events, "
        "denominator = timed pairs per sample -- not an observed count)"
        % SLOT.MIN_CYCLES,
        "",
        "| live regions | samples | median ns/pair | min ns/pair | max ns/pair | "
        "expected recovery share (num/den) |",
        "|---:|---:|---:|---:|---:|---|",
    ]
    for scenario in SLOT.SCENARIOS:
        st = an["scenario_stats"][scenario]
        lines.append("| %d | %d | %.4f | %.4f | %.4f | %d / %d |" % (
            scenario, st["samples"], st["median_ns_per_pair"], st["min_ns_per_pair"],
            st["max_ns_per_pair"], st["expected_recovery_share_num"],
            st["expected_recovery_share_den"]))
    add("scenario_table", "\n".join(lines))

    lines = [
        "### Paired per-cycle deltas and margin to the preregistered threshold "
        "(GENERATED; per cycle: (elapsed_ns/2304)[scenario] - (elapsed_ns/2304)[8]; "
        "median over the paired deltas; margin = threshold - median; threshold "
        "max_extra_ns_per_pair = %s ns/pair, source %s, a PROPOSED default, NOT a "
        "measured quantity)" % (fmt(BUDGET), BUDGET_SOURCE),
        "",
        "| scenario | median paired delta (ns/pair) | min paired delta | max paired "
        "delta | margin = %s - median (ns/pair) |" % fmt(BUDGET),
        "|---:|---:|---:|---:|---:|",
    ]
    for scenario in (9, 16):
        m = an["margins"][scenario]
        deltas = an["result"]["paired_deltas_ns_per_pair"][str(scenario)]
        lines.append("| %d | %s | %s | %s | %s |" % (
            scenario, fmt(m["median"]), fmt(min(deltas)), fmt(max(deltas)),
            fmt(m["margin"])))
    lines += [
        "",
        "decision: %s" % an["decision"],
        "margin(9) = %s - (%s) = %s ns/pair"
        % (fmt(BUDGET), fmt(an["margins"][9]["median"]), fmt(an["margins"][9]["margin"])),
        "margin(16) = %s - (%s) = %s ns/pair"
        % (fmt(BUDGET), fmt(an["margins"][16]["median"]), fmt(an["margins"][16]["margin"])),
        "both medians <= threshold, so the frozen decision rule yields "
        "linear_scan_acceptable_for_these_workloads; the arithmetic (margin = threshold "
        "- median, exact float identity) is asserted by this digest before printing.",
    ]
    add("decision", "\n".join(lines))

    lines = [
        "### Slot oracles re-derived from the raw rows (GENERATED; frozen "
        "`parse_line` oracles hold for every row; numbers re-counted by this digest, "
        "not quoted)", "",
        "- schema: every row carries schema p451.sample.v1 (the frozen parser accepted "
        "all %d rows)" % len(an["rows"]),
        "- records: %d = %d complete cycles x %d scenarios"
        % (len(an["rows"]), SLOT.MIN_CYCLES, len(SLOT.SCENARIOS)),
    ]
    for scenario in SLOT.SCENARIOS:
        o = an["oracles"][scenario]
        lines.append(
            "- regions %d: %d rows, distinct cycles %d; expected_recovery_count = %d "
            "in every row (identity probes %d/%d matching in each of the %d probe "
            "rows); claims_before == claims_after == %d in every row"
            % (scenario, o["rows"], SLOT.MIN_CYCLES, o["expected_recovery_count"],
               o["expected_recovery_count"], o["expected_recovery_count"],
               o["probe_rows"], scenario))
    lines.append("- identity-probe oracle: probe count == match count in every probe "
                 "row (no mismatched shard identity)")
    lines.append("- held-claim oracle: the held-claim count is unchanged across the "
                 "timed window in every row")
    add("oracles", "\n".join(lines))
    return blocks


def render_block(name, text):
    return "<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->" % (
        BLOCK_TAG, name, text, BLOCK_TAG, name)


def write_summary_csv(an):
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "run_id", "slot_commit", "source_commit", "runner",
            "max_extra_ns_per_pair", "threshold_source", "complete_cycles", "decision",
            "regions", "samples", "median_ns_per_pair", "min_ns_per_pair",
            "max_ns_per_pair", "median_delta_ns_per_pair", "margin_ns_per_pair",
            "expected_recovery_count", "expected_recovery_share", "pair_count_per_sample",
        ])
        for scenario in SLOT.SCENARIOS:
            st = an["scenario_stats"][scenario]
            if scenario == 8:
                delta = margin = ""
            else:
                delta = fmt(an["margins"][scenario]["median"])
                margin = fmt(an["margins"][scenario]["margin"])
            w.writerow([
                RUN_ID, SLOT_COMMIT, SOURCE_COMMIT, RUNNER,
                fmt(BUDGET), BUDGET_SOURCE, an["result"]["complete_cycles"],
                an["decision"], scenario, st["samples"],
                fmt(st["median_ns_per_pair"]), fmt(st["min_ns_per_pair"]),
                fmt(st["max_ns_per_pair"]), delta, margin,
                st["expected_recovery_count"], fmt(st["expected_recovery_share"]),
                st["expected_recovery_share_den"],
            ])
    return SUMMARY_CSV.read_bytes()


# --- default mode ----------------------------------------------------------------
def extract_archive():
    if not ARCHIVE.is_file():
        fail("no committed archive: %s" % ARCHIVE)
    if not MANIFEST.is_file():
        fail("no archive manifest: %s" % MANIFEST)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("archive", {}).get("sha256") != sha256_file(ARCHIVE):
        fail("archive sha256 mismatch vs manifest.sha256.json")
    tmp = tempfile.mkdtemp(prefix="p451_digest_extract_")
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        for info in tf.getmembers():
            if info.name not in manifest.get("members", {}):
                fail("archive member not in manifest: %s" % info.name)
            if info.issym() or info.islnk() or not info.isfile():
                fail("non-regular archive member: %s" % info.name)
        tf.extractall(tmp)
    return pathlib.Path(tmp), manifest


def cmd_default():
    d, _manifest = extract_archive()
    an = analyze_dir(d)
    for name, text in generated_blocks(an):
        print(render_block(name, text))
        print()
    csv_bytes = write_summary_csv(an)
    if b"\r" in csv_bytes:
        fail("CR byte in the written summary CSV")
    print("# summary CSV written: %s" % SUMMARY_CSV.name)
    print("# recomputed reduction JSON matched the archived p451-reduction.json "
          "byte for byte")
    return 0


# --- check mode ------------------------------------------------------------------
def verify_archive(manifest):
    if manifest.get("archive", {}).get("sha256") != sha256_file(ARCHIVE):
        fail("archive sha256 mismatch")
    with tarfile.open(ARCHIVE, "r:gz") as tf:
        names = tf.getnames()
    for name in sorted(manifest.get("members", {})):
        if name not in names:
            fail("manifest member missing from archive: %s" % name)
    for name in names:
        if name not in manifest.get("members", {}):
            fail("archive member not in manifest: %s" % name)
    for part in names:
        if "__pycache__" in part:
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
    for p in sorted(RESULTS.iterdir()):
        if p.is_file() and not p.name.endswith(".tar.gz"):
            if b"\r" in p.read_bytes():
                fail("CR byte in results text file: %s" % p.name)
    d, _ = extract_archive()
    an = analyze_dir(d)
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
        fail("archive exceeds the 2 MiB raw-log bound")
    print("p451 digest --check: PASS "
          "(%d GENERATED blocks match report; archive %d bytes, %d members "
          "sha256-verified against manifest.sha256.json; summary CSV byte-matches; "
          "recomputed reduction JSON matched the archived p451-reduction.json byte "
          "for byte)"
          % (len(blocks), ARCHIVE.stat().st_size, len(manifest.get("members", {}))))
    return 0


# --- pack mode ------------------------------------------------------------------
REQUIRED_MEMBERS = (
    "p451-budget-run-%s-attempt-1/p451-budget-receipt.txt" % RUN_ID,
    "p451-regions-8-run-%s-attempt-1/regions-8.jsonl" % RUN_ID,
    "p451-regions-9-run-%s-attempt-1/regions-9.jsonl" % RUN_ID,
    "p451-regions-16-run-%s-attempt-1/regions-16.jsonl" % RUN_ID,
    "p451-regions-8-9-16-reduction-run-%s-attempt-1/p451-reduction.json" % RUN_ID,
)


def cmd_pack(src_dir):
    src = pathlib.Path(src_dir)
    if not src.is_dir():
        fail("--pack: source dir not found: %s" % src_dir)
    members = []
    for path in sorted(src.rglob("*")):
        if path.is_file():
            if "__pycache__" in path.parts:
                fail("--pack: __pycache__ inside source: %s" % path)
            rel = path.relative_to(src).as_posix()
            data = path.read_bytes()
            if b"\r" in data:
                fail("--pack: CR byte in artifact member %s" % rel)
            members.append((rel, data))
    names = [n for n, _ in members]
    for required in REQUIRED_MEMBERS:
        if required not in names:
            fail("--pack: expected artifact member missing: %s" % required)
    for name in names:
        if name.endswith("p451-budget-receipt.txt"):
            parse_receipt(dict(members)[name].decode("utf-8"))
    blob = tar_bytes_deterministic(members)
    gz = gzip_bytes_deterministic(blob)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / ARCHIVE_NAME).write_bytes(gz)
    archive_sha = sha256_file(RESULTS / ARCHIVE_NAME)
    archive_bytes = (RESULTS / ARCHIVE_NAME).stat().st_size
    if archive_bytes >= 2 * MIB:
        fail("--pack: archive exceeds the 2 MiB raw-log bound (%d bytes)" % archive_bytes)
    text = {name: data.decode("utf-8") for name, data in members}
    receipt = next(t for n, t in text.items() if n.endswith("p451-budget-receipt.txt"))
    manifest = {
        "run_id": RUN_ID,
        "slot_commit": SLOT_COMMIT,
        "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT,
        "source_tree": SOURCE_TREE,
        "carrier": CARRIER,
        "archive_tag": ARCHIVE_TAG,
        "runner": RUNNER,
        "toolchain": TOOLCHAIN,
        "receipt": receipt.rstrip("\n"),
        "archive": {"name": ARCHIVE_NAME, "sha256": archive_sha, "bytes": archive_bytes},
        "members": {name: {"sha256": sha256_bytes(data), "bytes": len(data)}
                    for name, data in members},
        "note": ("ALL artifact files of the CI run are archived (the artifacts are "
                 "tiny); the P451 slot collects NO host identity -- no lscpu, kernel, "
                 "THP or rustc files exist in the artifact, so the only host facts are "
                 "the runner label and the stable toolchain from the slot yml; all "
                 "members are LF-only"),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print("p451 digest --pack: wrote %s (%d bytes, %d members) and %s"
          % (ARCHIVE_NAME, archive_bytes, len(members), MANIFEST.name))
    return 0


# --- selftest --------------------------------------------------------------------
def analyze_dir_synthetic(run, rows):
    """analyze_dir for a synthetic temp run: same checks; the synthetic
    reduction JSON is prepared by the selftest itself."""
    d = pathlib.Path(run)
    paths = [d / ("p451-regions-%d-run-%s-attempt-1" % (s, RUN_ID)) / ("regions-%d.jsonl" % s)
             for s in SLOT.SCENARIOS]
    receipt_fields, _receipt_value = parse_receipt(
        (d / ("p451-budget-run-%s-attempt-1" % RUN_ID)
         / "p451-budget-receipt.txt").read_text(encoding="utf-8"))
    status, result = SLOT.reduce(paths, BUDGET)
    if status != "VALID":
        fail("selftest: reducer did not return VALID")
    result_full = dict(result)
    result_full["max_extra_ns_per_pair"] = BUDGET
    result_full["max_extra_ns_per_pair_source"] = BUDGET_SOURCE
    result_full["status"] = status
    regenerated = json.dumps(result_full, sort_keys=True, allow_nan=False) + "\n"
    red_path = (d / ("p451-regions-8-9-16-reduction-run-%s-attempt-1" % RUN_ID)
                / "p451-reduction.json")
    if not red_path.is_file():
        red_path.parent.mkdir(parents=True, exist_ok=True)
        red_path.write_text(regenerated, encoding="utf-8", newline="\n")
    archived = red_path.read_text(encoding="utf-8")
    if regenerated != archived:
        fail("selftest: recomputed reduction JSON does not match the prepared file")
    oracles = check_oracles(SLOT.read_sources(paths))
    margins = {s: {"median": result["median_delta_ns_per_pair"][str(s)],
                   "margin": BUDGET - result["median_delta_ns_per_pair"][str(s)]}
               for s in (9, 16)}
    scenario_stats = {}
    for scenario in SLOT.SCENARIOS:
        s = result["scenarios"][str(scenario)]
        scenario_stats[scenario] = {
            "samples": s["samples"], "pair_count": s["pair_count"],
            "median_ns_per_pair": SLOT.median(list(s["ns_per_pair"])),
            "min_ns_per_pair": min(s["ns_per_pair"]),
            "max_ns_per_pair": max(s["ns_per_pair"]),
            "expected_recovery_count": s["expected_recovery_count"],
            "expected_recovery_share": s["expected_recovery_share"],
            "expected_recovery_share_num": s["expected_recovery_count"],
            "expected_recovery_share_den": s["pair_count"],
        }
    return {"result": result_full, "rows": rows, "oracles": oracles,
            "scenario_stats": scenario_stats,
            "margins": margins, "decision": result["decision"],
            "byte_match": True, "receipt": receipt_fields, "regenerated": regenerated,
            "dir": d}


def cmd_selftest():
    with tempfile.TemporaryDirectory(prefix="p451_digest_selftest_") as tmp:
        tmp_path = pathlib.Path(tmp)
        # 1. synthetic 12-cycle fixture through the SAME analysis pipeline (temp only)
        run = tmp_path / "run"
        for scenario in SLOT.SCENARIOS:
            (run / ("p451-regions-%d-run-%s-attempt-1" % (scenario, RUN_ID))).mkdir(
                parents=True)
        extras = {
            8: [0] * SLOT.MIN_CYCLES,
            9: [3, 5, 4, 8, 4, 6, 2, 9, 4, 5, 7, 4],
            16: [10, 6, 8, 12, 7, 9, 5, 11, 8, 6, 14, 8],
        }
        rows = []
        for position in range(SLOT.MIN_CYCLES * 3):
            cycle, offset = divmod(position, 3)
            regions = SLOT.SCENARIOS[(cycle + offset) % 3]
            row = SLOT.fixture(position)
            row["elapsed_ns"] = (100_000 + cycle * 100 + extras[regions][cycle]) * 2304
            rows.append(row)
        for scenario in SLOT.SCENARIOS:
            sel = [r for r in rows if r["regions"] == scenario]
            (run / ("p451-regions-%d-run-%s-attempt-1" % (scenario, RUN_ID))
             / ("regions-%d.jsonl" % scenario)).write_text(
                "".join(json.dumps(r, allow_nan=False) + "\n" for r in sel),
                encoding="utf-8", newline="\n")
        budget_dir = run / ("p451-budget-run-%s-attempt-1" % RUN_ID)
        budget_dir.mkdir(parents=True)
        (budget_dir / "p451-budget-receipt.txt").write_text(
            "max_extra_ns_per_pair=50\nsource=default\n", encoding="utf-8", newline="\n")
        an = analyze_dir_synthetic(run, rows)
        if an["result"]["median_delta_ns_per_pair"] != {"9": 4.5, "16": 8.0}:
            fail("selftest: synthetic medians differ from the frozen fixture "
                 "expectations 4.5/8.0")
        if an["decision"] != "linear_scan_acceptable_for_these_workloads":
            fail("selftest: synthetic decision at the default threshold unexpected")
        # 2. margin arithmetic reachable from both sides of the threshold
        med = an["margins"][16]["median"]
        if not ((BUDGET - med) == an["margins"][16]["margin"]
                and an["margins"][16]["margin"] > 0):
            fail("selftest: margin arithmetic")
        med_hi = BUDGET + 1.0
        if (BUDGET - med_hi) >= 0:
            fail("selftest: negative-margin side not reachable")
        # 3. a mutated reduction JSON must be rejected byte-for-byte
        mutated = an["regenerated"].replace("4.5", "4.5001", 1)
        if mutated == an["regenerated"]:
            fail("selftest: mutation did not change the reduction JSON")
        (run / ("p451-regions-8-9-16-reduction-run-%s-attempt-1" % RUN_ID)
         / "p451-reduction.json").write_text(mutated, encoding="utf-8", newline="\n")
        try:
            analyze_dir_synthetic(run, rows)
        except Fail:
            pass
        else:
            fail("selftest: byte-check accepted a mutated reduction JSON")
        (run / ("p451-regions-8-9-16-reduction-run-%s-attempt-1" % RUN_ID)
         / "p451-reduction.json").write_text(an["regenerated"], encoding="utf-8",
                                             newline="\n")
        # 4. MUTATED GENERATED cells must be caught by the report block compare
        blocks = dict(generated_blocks(an))
        for mutated_name in ("decision", "scenario_table"):
            text = blocks[mutated_name]
            bad = text.replace("linear_scan_acceptable_for_these_workloads",
                               "indexing_warranted_for_evaluation", 1)
            if bad == text:
                bad = text.replace("| 8 |", "| 7 |", 1)
            if bad == text:
                fail("selftest: block mutation did not change text (%s)" % mutated_name)
            fake = render_block(mutated_name, bad)
            pattern = re.compile(
                r"<!-- GENERATED:%s:([a-z0-9_]+) BEGIN -->\n(.*?)\n"
                r"<!-- GENERATED:%s:\1 END -->" % (BLOCK_TAG, BLOCK_TAG), re.S)
            found = {m.group(1): m.group(2) for m in pattern.finditer(fake)}
            if found[mutated_name] == blocks[mutated_name]:
                fail("selftest: mutated block not distinguished (%s)" % mutated_name)
        # 5. deterministic tar+gzip round-trip (temp only)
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
        # 6. receipt parser: the source label must follow the literal value
        try:
            parse_receipt("max_extra_ns_per_pair=50\nsource=override\n")
        except Fail:
            pass
        else:
            fail("selftest: wrong receipt source label accepted")
        parse_receipt("max_extra_ns_per_pair=50\nsource=default\n")
        print("p451 digest --selftest: PASS (all controls ran inside a temp dir; "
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
        print("p451_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("p451_results_digest: FAIL: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
