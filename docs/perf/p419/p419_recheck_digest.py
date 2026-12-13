#!/usr/bin/env python3
"""P419 carve-first recheck digest (task #417b).

Recomputes the P419 carve-first recheck results from the archived, immutable
recheck CI cells in `results_recheck_20261213/` (repository-relative), and
emits `../P419_CARVE_FIRST_RECHECK_RESULTS_summary.csv` and the generated
companion `../P419_CARVE_FIRST_RECHECK_RESULTS_generated.md`.

The companion file contains EXACTLY the digest stdout: the four status lines
followed by the generated block (byte-for-byte, LF line endings). The report
`../P419_CARVE_FIRST_RECHECK_RESULTS.md` reproduces only the generated block
between the standard markers; `--check-report` validates BOTH byte
relationships (report block bytes == companion block bytes; companion file
bytes == freshly computed digest stdout bytes) and never writes anything.

Labeling (verified repository history, not asserted by this script's data):
the "before PR 512" measurement is the throwaway, never-merged P419 slot
commit `11a212aac...` based on main `5c58fca1f...`; the "after PR 512"
recheck is slot commit `572387673...` based on main `442d0ffa8...`, which
contains the PR 512 merge `3c9a450d2...`. The two histories are separate;
the old slot is never called "PR512" and the two measurements are never
pooled. The digest fail-closed asserts the slot-commit prefixes.

The digest imports and CALLS the existing P419 slot validator and slot
reducer (`p419_slot_validator.py`, `p419_slot_reducer.py`) on each cell's
decompressed raw records. The reducer is called for the PAIRED TIME
INTERVALS only (geometric-mean log ratios with two-sided 95% Student-t
intervals, df = 11, n = 12) — NEVER as the source of RSS-threshold inputs:
all RSS decisions use exact arm medians of `peak_rss` BYTES from the raw
records (unit MiB = bytes / 1_048_576), with ratios, deltas and the strict
dual rule `ratio > 1.10 AND delta > 64 MiB` computed on UNROUNDED numbers
before any formatting, for both candidate-vs-off-sefer and off-sefer-vs-mi.

Fail-closed on:
- exactly 7 jobs (grow64/growmix/regrow/wild/phase = small, large/vecgrow =
  guard), 12 repetitions x four required arms each;
- strict JSON parsing that REJECTS duplicate object keys AND the non-strict
  constants NaN / Infinity / -Infinity (with explicit negative controls in
  the digest self-check that fail if any of the three is accepted);
- binary SHA-256 sidecars and the build_identity judge_off=feature_off /
  judge_on=feature_on mapping consistency;
- the validator's own fail-closed checks, including the carve-first
  activation oracle on every small scenario;
- an independently implemented median/relation recalculation assertion
  (`statistics.median` vs a sorted-middle calculation, plus raw-derived
  ratio/delta/booleans), including the assertion that the after-PR-512
  `regrow` off-sefer/mi relation corresponds to 693043200 / 617355264 bytes
  (ratio ~1.1226, delta ~72.2 MiB) with the dual-rule breach exactly true.

Old-vs-recheck comparison values are read from the archived BEFORE-PR-512
cells in `results/` through the SAME P419 reducer (never hard-coded).

Standalone use (stdlib only, no cargo, no measurements):
  python -B -I docs/perf/p419/p419_recheck_digest.py
  python -B -I docs/perf/p419/p419_recheck_digest.py --check-report REPORT.md
"""

import contextlib
import csv
import gzip
import hashlib
import importlib
import io
import json
import os
import pathlib
import re
import statistics
import sys
import tempfile

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))  # required under -I: import sibling modules
p419_slot_validator = importlib.import_module("p419_slot_validator")
p419_slot_reducer = importlib.import_module("p419_slot_reducer")

N_REPS = 12
MIB = 1_048_576
SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase", "large", "vecgrow")
OFF, CARVE0, CARVE1, MI = p419_slot_reducer.ARMS
FEATURES = {
    "feature_off": "production internals bench-internals alloc-decommit",
    "feature_on": "production internals bench-internals carve-first alloc-decommit",
}
RECHECK_ARCHIVE = _HERE / "results_recheck_20261213"
BEFORE_ARCHIVE = _HERE / "results"
CSV_PATH = _HERE.parent / "P419_CARVE_FIRST_RECHECK_RESULTS_summary.csv"
MD_PATH = _HERE.parent / "P419_CARVE_FIRST_RECHECK_RESULTS_generated.md"
BEGIN = "<!-- BEGIN GENERATED P419 CARVE-FIRST RECHECK RESULTS -->"
END = "<!-- END GENERATED P419 CARVE-FIRST RECHECK RESULTS -->"
CELL_FILES = ("bins.sha256", "build_identity.txt", "machine.txt", "status.txt",
              "raw.jsonl.gz", "smoke.jsonl.gz")
REQUIRED_RATIO_LABELS = {
    "primary": "sefer_carve1[feature_on]/sefer[feature_off]",
    "carve1_vs_carve0": "sefer_carve1[feature_on]/sefer_carve0[feature_on]",
    "carve1_vs_mi": "sefer_carve1[feature_on]/mi[feature_on]",
    "control_off_vs_mi": "sefer[feature_off]/mi[feature_on]",
}
BEFORE_COMMIT_PREFIX = "11a212aac"
BEFORE_BASE_SHORT = "5c58fca1f"
AFTER_COMMIT_PREFIX = "572387673"
AFTER_BASE_SHORT = "442d0ffa8"
BEFORE_LABEL = f"Before PR 512 (slot `{BEFORE_COMMIT_PREFIX}`, base `{BEFORE_BASE_SHORT}...`)"
AFTER_LABEL = f"After PR 512 (slot `{AFTER_COMMIT_PREFIX}`, base `{AFTER_BASE_SHORT}...`)"
# Verified repository history (read-only git evidence in the report): the
# before-PR-512 slot commit is a throwaway measurement branch based on main
# 5c58fca1f... and was never merged; the PR 512 merge 3c9a450d2... lies in
# the recheck base main 442d0ffa8.... Histories are separate; never pooled.
HISTORY_NOTE = (
    "The two archives come from SEPARATE histories: the before-PR-512 slot "
    f"commit `{BEFORE_COMMIT_PREFIX}` (throwaway measurement branch, never "
    f"merged) is based on main `{BEFORE_BASE_SHORT}`, which predates PR 512; "
    f"the after-PR-512 slot commit `{AFTER_COMMIT_PREFIX}` is based on main "
    f"`{AFTER_BASE_SHORT}`, which contains the PR 512 merge `3c9a450d2`. The "
    "before-PR-512 slot is therefore NOT called \"PR512\"; hosts, builds and "
    "commits differ and the two measurements are never pooled.")


class DigestError(Exception):
    pass


def fail(message):
    raise DigestError(message)


def require(ok, message):
    if not ok:
        fail(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _reject_json_constant(name):
    fail(f"non-strict JSON constant rejected: {name}")


def strict_json(text, label):
    """json.loads, failing closed on duplicate object keys (BFS order) and
    on the non-strict constants NaN / Infinity / -Infinity."""
    def hook(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                fail(f"{label}: duplicate JSON key {key!r}")
            seen[key] = value
        return seen
    try:
        return json.loads(text, object_pairs_hook=hook,
                          parse_constant=_reject_json_constant)
    except DigestError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        fail(f"{label}: invalid JSON: {exc}")


def json_negative_controls():
    """Digest self-check: NaN / Infinity / -Infinity MUST be rejected; fail
    closed if any of the three negative controls is accepted."""
    for text, name in (("{\"x\": NaN}", "NaN"), ("{\"x\": Infinity}", "Infinity"),
                       ("{\"x\": -Infinity}", "-Infinity")):
        try:
            strict_json(text, "negative-control")
        except DigestError:
            continue
        fail(f"negative control FAILED: strict JSON accepted {name} in {text!r}")


def parse_jsonl(data, label):
    return [strict_json(line, label) for line in data.decode("utf-8").splitlines() if line.strip()]


def verify_provenance(cell):
    """Fail-closed provenance: either per-payload `*.source.sha256` sidecars
    (original archive layout) or a `manifest.sha256` over every retained file
    (recheck archive layout, #417b phase 1)."""
    if (cell / "manifest.sha256").is_file():
        entries = {}
        for line in (cell / "manifest.sha256").read_text(encoding="ascii").splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line.strip())
            require(m is not None, f"{cell.name}: malformed manifest line: {line!r}")
            require(m.group(2) not in entries and m.group(2) != "manifest.sha256",
                    f"{cell.name}: bad/duplicate manifest entry {m.group(2)!r}")
            entries[m.group(2)] = m.group(1)
        present = {item.name for item in cell.iterdir() if item.is_file()} - {"manifest.sha256"}
        require(set(entries) == present,
                f"{cell.name}: manifest does not cover exactly the retained files "
                f"(manifest={sorted(entries)}, present={sorted(present)})")
        for name, digest in entries.items():
            require(sha256((cell / name).read_bytes()) == digest,
                    f"{cell.name}: manifest SHA-256 mismatch for {name}")
        return False
    for name in ("raw.jsonl.source.sha256", "smoke.jsonl.source.sha256"):
        require((cell / name).is_file(), f"{cell.name}: missing {name}")
    return True


def check_identity(cell, expected_kind):
    """Binary hashes and build_identity consistency, fail closed."""
    binary_hashes = {}
    for line in (cell / "bins.sha256").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})\s+\S*/(judge_off|judge_on)", line.strip())
        require(m is not None, f"{cell.name}: malformed binary hash line: {line!r}")
        require(m.group(2) not in binary_hashes, f"{cell.name}: duplicate {m.group(2)} hash")
        binary_hashes[m.group(2)] = m.group(1)
    require(set(binary_hashes) == {"judge_off", "judge_on"},
            f"{cell.name}: expected hashes for judge_off and judge_on")
    require(binary_hashes["judge_off"] != binary_hashes["judge_on"],
            f"{cell.name}: expected two distinct executable hashes")
    identities = {}
    for line in (cell / "build_identity.txt").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"binary_mode (judge_off|judge_on)=(feature_off|feature_on)", line.strip())
        require(m is not None, f"{cell.name}: malformed build identity line: {line!r}")
        require(m.group(1) not in identities, f"{cell.name}: duplicate build identity")
        identities[m.group(1)] = m.group(2)
    require(identities == {"judge_off": "feature_off", "judge_on": "feature_on"},
            f"{cell.name}: build identity mapping mismatch")
    mode_hashes = {identities[name]: binary_hashes[name] for name in binary_hashes}
    require(set(mode_hashes) == set(FEATURES) and len(set(mode_hashes.values())) == 2,
            f"{cell.name}: mode-to-binary hash mapping is not two distinct binaries")
    machine = (cell / "machine.txt").read_text(encoding="utf-8")
    require(re.search(r"^kind:\s*" + re.escape(expected_kind) + r"\s*$", machine, re.M) is not None,
            f"{cell.name}: machine.txt kind does not match slot cell")
    require(re.search(r"^scenario:\s*" + re.escape(cell.name) + r"\s*$", machine, re.M) is not None,
            f"{cell.name}: machine.txt scenario does not match slot cell")
    commit = re.search(r"^git HEAD:\s*([0-9a-f]{40,64})\s*$", machine, re.M)
    cpu = re.search(r"^cpu:\s*(.*?)\s+\((\d+) logical cores\)\s*$", machine, re.M)
    kernel = re.search(r"^kernel:\s*(.*?)\s*$", machine, re.M)
    require(commit and cpu and kernel, f"{cell.name}: machine identity fields incomplete")
    return {"binary_hashes": mode_hashes, "commit": commit.group(1),
            "cpu": cpu.group(1), "cores": int(cpu.group(2)), "os": kernel.group(1)}


def check_smoke(smoke, scenario):
    require(len(smoke) == 4, f"{scenario}: expected exactly 4 smoke records, got {len(smoke)}")
    arms = []
    for row in smoke:
        pair = (row.get("binary_mode"), row.get("arm"))
        require(pair in p419_slot_reducer.ARMS and row.get("scenario") == scenario,
                f"{scenario}: smoke record has unexpected scenario/arm/mode: {pair}")
        mode, arm = pair
        requested, resolved = row.get("carve_first_requested"), row.get("carve_first_resolved")
        want = {"sefer": False, "sefer_carve0": False,
                "sefer_carve1": True}.get(arm) if mode == "feature_on" else None
        require(requested is want and resolved is want,
                f"{scenario}: smoke {mode}/{arm} requested/resolved readback mismatch: "
                f"{requested!r}/{resolved!r}, expected {want!r}")
        if want is None:
            require(row.get("carve_first_readback_scope") == "not_applicable_binary_or_arm",
                    f"{scenario}: smoke {mode}/{arm} n/a readback scope mismatch")
        arms.append(pair)
    require(sorted(arms) == sorted(p419_slot_reducer.ARMS),
            f"{scenario}: smoke does not contain each required arm exactly once")


def decompress(cell, name, use_sidecars):
    try:
        with gzip.open(cell / (name + ".gz"), "rb") as stream:
            content = stream.read()
    except (OSError, EOFError) as exc:
        fail(f"{cell.name}: cannot decompress {name}.gz: {exc}")
    if use_sidecars:
        sidecar = (cell / (name + ".source.sha256")).read_text(encoding="ascii").strip()
        match = re.fullmatch(r"([0-9a-f]{64})  source file: " + re.escape(name), sidecar)
        require(match is not None and match.group(1) == sha256(content),
                f"{cell.name}: {name} source SHA-256 sidecar mismatch")
    return content


def open_cell(archive, scenario):
    """Verify one archived cell; return (identity, raw, smoke). Fail closed."""
    cell = archive / scenario
    require(cell.is_dir(), f"{archive.name}: missing cell directory {scenario}")
    for filename in CELL_FILES:
        require((cell / filename).is_file(), f"{scenario}: missing {filename}")
    use_sidecars = verify_provenance(cell)
    kind = "small" if scenario in p419_slot_validator.SMALL_SCENARIOS else "guard"
    identity = check_identity(cell, kind)
    raw = parse_jsonl(decompress(cell, "raw.jsonl", use_sidecars), f"{scenario}/raw.jsonl")
    smoke = parse_jsonl(decompress(cell, "smoke.jsonl", use_sidecars), f"{scenario}/smoke.jsonl")
    for row in raw:
        require(row.get("scenario") == scenario, f"{scenario}: raw scenario mismatch")
        require(row.get("peak_rss") > 0, f"{scenario}: nonpositive peak_rss")
        require(row.get("ns_per_op") > 0, f"{scenario}: nonpositive ns_per_op")
    check_smoke(smoke, scenario)
    return {"kind": kind, **identity}, raw, smoke


def write_raw_temp(raw):
    handle, name = tempfile.mkstemp(prefix="p419-recheck-raw-", suffix=".jsonl")
    path = pathlib.Path(name)
    os.write(handle, b"\n".join(
        json.dumps(record, separators=(",", ":")).encode("utf-8") for record in raw) + b"\n")
    os.close(handle)
    return path


def call_validator(raw, scenario, kind):
    """Call the EXISTING P419 slot validator in-process; fail closed."""
    path = write_raw_temp(raw)
    try:
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            try:
                p419_slot_validator.validate(str(path), scenario, kind, N_REPS)
            except SystemExit as exc:
                fail(f"{scenario}: slot validator failed: {exc}")
    finally:
        path.unlink()
    verdict = sink.getvalue().strip()
    require(verdict.startswith("validation ok: 48 records"),
            f"{scenario}: unexpected validator verdict: {verdict!r}")
    return verdict


def parse_ratio_row(line, label, scenario):
    m = re.match(r"\|\s*" + re.escape(label) + r"\s*\|\s*([\d.]+) \[([\d.]+); ([\d.]+)\]\s*\|\s*(.*?)\s*\|", line)
    require(m is not None, f"reducer output: cannot parse ratio row for {label}: {line!r}")
    note = m.group(4)
    require(note != "", f"{scenario}: reducer ratio row for {label} has empty flag column")
    return (tuple(float(m.group(i)) for i in (1, 2, 3)), note)


def call_reducer(raw, scenario):
    """Call the EXISTING P419 slot reducer in-process; parse its paired TIME
    interval rows (and the primary-row criterion flag) from its markdown.
    The reducer is NOT used for RSS-threshold inputs: RSS decisions below use
    exact peak_rss byte medians from the raw records."""
    path = write_raw_temp(raw)
    outp = path.with_suffix(".out.md")
    try:
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            try:
                p419_slot_reducer.reduce(str(path), str(outp), scenario)
            except SystemExit as exc:
                fail(f"{scenario}: slot reducer failed: {exc}")
        markdown = outp.read_text(encoding="utf-8")
    finally:
        path.unlink()
        with contextlib.suppress(OSError):
            outp.unlink()
    ratios = {}
    primary_note = None
    for line in markdown.splitlines():
        for name, label in REQUIRED_RATIO_LABELS.items():
            if f"| {label} |" in line:
                require(name not in ratios, f"{scenario}: duplicate reducer ratio row {name}")
                ratios[name], note = parse_ratio_row(line, label, scenario)
                if name == "primary":
                    primary_note = note
    require(set(ratios) == set(REQUIRED_RATIO_LABELS),
            f"{scenario}: reducer ratio table incomplete, got {sorted(ratios)}")
    require(primary_note is not None, f"{scenario}: reducer primary criterion flag missing")
    require(len(markdown.splitlines()) > 10, f"{scenario}: reducer markdown unexpectedly short")
    return {"ratios": ratios, "primary_note": primary_note, "markdown": markdown}


def index_raw(raw, scenario):
    """Index raw records by (rep, binary_mode, arm); fail closed on
    duplicates and on missing/extra reps per required arm."""
    by = {}
    for row in raw:
        key = (row["rep"], row["binary_mode"], row["arm"])
        require(key not in by, f"{scenario}: duplicate raw record {key}")
        by[key] = row
    for pair in p419_slot_reducer.ARMS:
        reps = sorted(key[0] for key in by if key[1:] == pair)
        require(reps == list(range(1, N_REPS + 1)),
                f"{scenario}: {pair} must have reps 1..{N_REPS} exactly once")
    return by


def activation_values(raw, scenario):
    """True-arm timed-window carve_first_blocks_before_first_discovery, rep 1..12."""
    by = index_raw(raw, scenario)
    return [by[(rep, *CARVE1)]["carve_first_counters"][
        "carve_first_blocks_before_first_discovery"] for rep in range(1, N_REPS + 1)]


def median_independent(values):
    """Independently implemented median via the sorted-middle definition."""
    ordered = sorted(values)
    n = len(ordered)
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def arm_median_rss_bytes(raw, scenario):
    """Exact arm medians of peak_rss BYTES from the raw records, with an
    independent recalculation assertion (statistics.median vs the
    sorted-middle calculation). No rounding anywhere."""
    by = index_raw(raw, scenario)
    medians = {}
    for pair in p419_slot_reducer.ARMS:
        values = [by[(rep, *pair)]["peak_rss"] for rep in range(1, N_REPS + 1)]
        for value in values:
            require(float(value).is_integer(),
                    f"{scenario}: {pair} peak_rss is not an integer byte count: {value!r}")
        m1 = statistics.median(values)
        m2 = median_independent(values)
        require(m1 == m2,
                f"{scenario}: independent median recalculation mismatch for {pair}: "
                f"{m1!r} vs {m2!r}")
        medians[pair] = m1
    return medians


def truth(value):
    return "true" if value else "false"


def dual(ratio, delta_mib):
    """Strict dual memory rule on UNROUNDED numbers: ratio > 1.10 AND
    delta > 64 MiB (both required)."""
    return ratio > 1.10 and delta_mib > 64.0


def rss_relations(cell):
    """Exact RSS relations from peak_rss BYTES, computed on unrounded values
    before formatting. ratio = numerator bytes / denominator bytes;
    delta MiB = (numerator - denominator) bytes / 1_048_576."""
    b = cell["rss_bytes"]
    off, carve1, mi = b[OFF], b[CARVE1], b[MI]
    small = cell["kind"] == "small"
    cand_ratio, cand_delta = carve1 / off, (carve1 - off) / MIB
    off_ratio, off_delta = off / mi, (off - mi) / MIB
    return {
        "candidate_vs_off_sefer": {
            "numerator": "sefer_carve1[feature_on]", "denominator": "sefer[feature_off]",
            "ratio": cand_ratio, "delta_mib": cand_delta,
            "breach": small and dual(cand_ratio, cand_delta)},
        "off_sefer_vs_mi": {
            "numerator": "sefer[feature_off]", "denominator": "mi[feature_on]",
            "ratio": off_ratio, "delta_mib": off_delta,
            "breach": small and dual(off_ratio, off_delta)},
    }


def criterion_outcome(cell):
    """Per-scenario reducer growth criterion, generated from the ACTUAL ratio
    intervals: (1) candidate / sefer[feature_off] 95% upper CI < 1 AND
    (2) sefer[feature_off] / mi control 95% interval includes 1."""
    r = cell["reduced"]["ratios"]
    primary, ctrl = r["primary"], r["control_off_vs_mi"]
    upper = primary[2] < 1.0
    includes = ctrl[1] <= 1.0 <= ctrl[2]
    note = cell["reduced"]["primary_note"]
    claimable = "GROWTH claimable" in note and "not claimable" not in note
    require(claimable == (upper and includes),
            f"{cell['scenario']}: digest criterion outcome {(upper, includes)} disagrees "
            f"with the reducer primary-row flag {note!r}")
    return {"upper": upper, "includes": includes,
            "overall": "claimable" if (upper and includes) else "not claimable",
            "upper_ci": primary[2], "ctrl_interval": (ctrl[1], ctrl[2])}


def fmt(value):
    return f"{value[0]:.4f} [{value[1]:.4f}; {value[2]:.4f}]"


def collect(archive, scenario, with_validator, commit_prefix):
    identity, raw, smoke = open_cell(archive, scenario)
    require(identity["commit"].startswith(commit_prefix),
            f"{scenario}: slot commit {identity['commit']} does not match the expected "
            f"{commit_prefix} prefix for this archive")
    reduced = call_reducer(raw, scenario)
    verdict = call_validator(raw, scenario, identity["kind"]) if with_validator else (
        "not re-run (original archived cell; digest recomputes through the same P419 reducer)")
    values = activation_values(raw, scenario)
    activation_ok = all(v > 0 for v in values) if identity["kind"] == "small" else None
    rss_bytes = arm_median_rss_bytes(raw, scenario)
    return {"scenario": scenario, **identity, "raw": raw, "reduced": reduced,
            "verdict": verdict, "activation": values, "activation_ok": activation_ok,
            "rss_bytes": rss_bytes, "relations": None, "criterion": None}


def write_csv(cells):
    fields = ["scenario", "kind", "slot_commit_sha", "measurement_phase", "base_main_sha",
              "cpu", "logical_cores", "os",
              "repetitions_per_arm", "raw_records", "smoke_records",
              "feature_off_binary_sha256", "feature_off_features", "feature_off_identity",
              "feature_on_binary_sha256", "feature_on_features", "feature_on_identity",
              "candidate_sefer_carve1_over_feature_off_sefer_ratio",
              "candidate_ratio_95ci_low", "candidate_ratio_95ci_high",
              "candidate_over_feature_on_carve0_ratio",
              "candidate_over_carve0_ratio_95ci_low", "candidate_over_carve0_ratio_95ci_high",
              "candidate_over_mi_ratio", "candidate_over_mi_ratio_95ci_low",
              "candidate_over_mi_ratio_95ci_high",
              "feature_off_sefer_over_mi_control_ratio",
              "control_ratio_95ci_low", "control_ratio_95ci_high",
              "sefer_feature_off_median_peak_rss_bytes",
              "sefer_carve0_feature_on_median_peak_rss_bytes",
              "sefer_carve1_feature_on_median_peak_rss_bytes",
              "mi_feature_on_median_peak_rss_bytes",
              "sefer_feature_off_median_peak_rss_MiB",
              "sefer_carve0_feature_on_median_peak_rss_MiB",
              "sefer_carve1_feature_on_median_peak_rss_MiB",
              "mi_feature_on_median_peak_rss_MiB",
              "sefer_carve1_feature_on_median_rss_ratio_vs_feature_off_sefer",
              "sefer_carve1_feature_on_median_rss_delta_vs_feature_off_sefer_MiB",
              "sefer_feature_off_over_mi_median_rss_ratio",
              "sefer_minus_mi_median_rss_delta_MiB",
              "sefer_vs_mi_rss_dual_rule_exact_ratio_gt_1.10_AND_delta_gt_64MiB",
              "rss_breach_exact_criterion_ratio_gt_1.10_AND_delta_gt_64MiB",
              "carve1_timed_window_blocks_before_first_discovery_by_rep_1_to_12",
              "activation_ok_small_only", "validator_verdict"]
    byte_columns = {OFF: "sefer_feature_off_median_peak_rss_bytes",
                    CARVE0: "sefer_carve0_feature_on_median_peak_rss_bytes",
                    CARVE1: "sefer_carve1_feature_on_median_peak_rss_bytes",
                    MI: "mi_feature_on_median_peak_rss_bytes"}
    mib_columns = {OFF: "sefer_feature_off_median_peak_rss_MiB",
                   CARVE0: "sefer_carve0_feature_on_median_peak_rss_MiB",
                   CARVE1: "sefer_carve1_feature_on_median_peak_rss_MiB",
                   MI: "mi_feature_on_median_peak_rss_MiB"}
    with CSV_PATH.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for cell in cells:
            r, rel = cell["reduced"]["ratios"], cell["relations"]
            cand, offmi = rel["candidate_vs_off_sefer"], rel["off_sefer_vs_mi"]
            row = {"scenario": cell["scenario"], "kind": cell["kind"],
                   "slot_commit_sha": cell["commit"],
                   "measurement_phase": "after_PR_512_recheck",
                   "base_main_sha": "442d0ffa8637446ef7cc6fc7525c5ceb184dcb6e",
                   "cpu": cell["cpu"],
                   "logical_cores": cell["cores"], "os": cell["os"],
                   "repetitions_per_arm": N_REPS, "raw_records": 48, "smoke_records": 4,
                   "feature_off_binary_sha256": cell["binary_hashes"]["feature_off"],
                   "feature_off_features": FEATURES["feature_off"],
                   "feature_off_identity": "judge_off=feature_off",
                   "feature_on_binary_sha256": cell["binary_hashes"]["feature_on"],
                   "feature_on_features": FEATURES["feature_on"],
                   "feature_on_identity": "judge_on=feature_on",
                   "candidate_sefer_carve1_over_feature_off_sefer_ratio": f"{r['primary'][0]:.8f}",
                   "candidate_ratio_95ci_low": f"{r['primary'][1]:.8f}",
                   "candidate_ratio_95ci_high": f"{r['primary'][2]:.8f}",
                   "candidate_over_feature_on_carve0_ratio": f"{r['carve1_vs_carve0'][0]:.8f}",
                   "candidate_over_carve0_ratio_95ci_low": f"{r['carve1_vs_carve0'][1]:.8f}",
                   "candidate_over_carve0_ratio_95ci_high": f"{r['carve1_vs_carve0'][2]:.8f}",
                   "candidate_over_mi_ratio": f"{r['carve1_vs_mi'][0]:.8f}",
                   "candidate_over_mi_ratio_95ci_low": f"{r['carve1_vs_mi'][1]:.8f}",
                   "candidate_over_mi_ratio_95ci_high": f"{r['carve1_vs_mi'][2]:.8f}",
                   "feature_off_sefer_over_mi_control_ratio": f"{r['control_off_vs_mi'][0]:.8f}",
                   "control_ratio_95ci_low": f"{r['control_off_vs_mi'][1]:.8f}",
                   "control_ratio_95ci_high": f"{r['control_off_vs_mi'][2]:.8f}",
                   "sefer_carve1_feature_on_median_rss_ratio_vs_feature_off_sefer":
                       f"{cand['ratio']:.10f}",
                   "sefer_carve1_feature_on_median_rss_delta_vs_feature_off_sefer_MiB":
                       f"{cand['delta_mib']:.6f}",
                   "sefer_feature_off_over_mi_median_rss_ratio": f"{offmi['ratio']:.10f}",
                   "sefer_minus_mi_median_rss_delta_MiB": f"{offmi['delta_mib']:.6f}",
                   "sefer_vs_mi_rss_dual_rule_exact_ratio_gt_1.10_AND_delta_gt_64MiB":
                       truth(offmi["breach"]),
                   "rss_breach_exact_criterion_ratio_gt_1.10_AND_delta_gt_64MiB":
                       truth(cand["breach"]),
                   "carve1_timed_window_blocks_before_first_discovery_by_rep_1_to_12":
                       ";".join(str(v) for v in cell["activation"]),
                   "activation_ok_small_only":
                       "n/a_guard" if cell["activation_ok"] is None else truth(cell["activation_ok"]),
                   "validator_verdict": cell["verdict"]}
            for pair in p419_slot_reducer.ARMS:
                row[byte_columns[pair]] = str(int(cell["rss_bytes"][pair]))
                row[mib_columns[pair]] = f"{cell['rss_bytes'][pair] / MIB:.6f}"
            writer.writerow(row)


def criterion_cell(cell):
    outcome = cell["criterion"]
    c1 = (f"passes (upper CI {outcome['upper_ci']:.4f} < 1)" if outcome["upper"] else
          f"FAILED (upper CI {outcome['upper_ci']:.4f} >= 1)")
    lo, hi = outcome["ctrl_interval"]
    c2 = (f"passes ([{lo:.4f}; {hi:.4f}] includes 1)" if outcome["includes"] else
          f"FAILED ([{lo:.4f}; {hi:.4f}] excludes 1)")
    return c1, c2, outcome["overall"]


def render_markdown(cells, before_cells):
    after_pass_1 = [c["scenario"] for c in cells if c["criterion"]["upper"]]
    after_pass_2 = [c["scenario"] for c in cells if c["criterion"]["includes"]]
    lines = [BEGIN,
             "## P419 carve-first recheck results (results_recheck_20261213)", "",
             "Recomputed by `p419_recheck_digest.py` from the archived recheck CI cells: seven "
             "independent jobs (5 small, 2 guard), 12 paired repetitions per required arm and four "
             "required arms `(feature_off, sefer)`, `(feature_on, sefer_carve0)`, "
             "`(feature_on, sefer_carve1)`, `(feature_on, mi)` rotated on one host. Each timing "
             "ratio is the paired geometric mean of per-repetition `ns_per_op` numerator / "
             "denominator with a two-sided 95% Student-t interval on log ratios (n = 12, df = 11). "
             "Bench-internals instrumentation overhead is included; not uninstrumented performance. "
             "The existing P419 slot validator and slot reducer were called on every cell's "
             "decompressed archived raw records; the reducer is used for the PAIRED TIME INTERVALS "
             "only. Every RSS decision uses EXACT arm medians of `peak_rss` BYTES from the raw "
             "records (MiB = bytes / 1_048_576), with ratios, deltas and the strict dual criterion "
             "`ratio > 1.10 AND delta > 64 MiB` computed on UNROUNDED numbers before formatting — "
             "never the reducer's one-decimal RSS presentation — for both the unchanged "
             "candidate-vs-feature-off-sefer rule and the separate sefer-vs-mi memory relation "
             "(ratio = sefer[feature_off] / mi[feature_on] median peak RSS, numerator over named "
             "denominator; delta = sefer[feature_off] minus mi[feature_on] median peak RSS, MiB) "
             "(small scenarios only; guard scenarios are n/a).", "",
             "| Scenario | Kind | Slot commit | CPU / OS | Feature-off binary (features; SHA-256) | Feature-on binary (features; SHA-256) |",
             "|---|---|---|---|---|---|"]
    for cell in cells:
        lines.append(f"| {cell['scenario']} | {cell['kind']} | `{cell['commit']}` | "
                     f"{cell['cpu']} / {cell['os']} | "
                     f"`{FEATURES['feature_off']}`; `{cell['binary_hashes']['feature_off']}` | "
                     f"`{FEATURES['feature_on']}`; `{cell['binary_hashes']['feature_on']}` |")
    lines += ["", "| Scenario | Candidate sefer_carve1 / sefer[feature_off] (ratio; 95% CI) | "
              "Candidate / sefer_carve0 (ratio; 95% CI) | Candidate / mi (ratio; 95% CI) | "
              "Control sefer[feature_off] / mi (ratio; 95% CI) |",
              "|---|---:|---:|---:|---:|"]
    for cell in cells:
        r = cell["reduced"]["ratios"]
        lines.append(f"| {cell['scenario']} | {fmt(r['primary'])} | {fmt(r['carve1_vs_carve0'])} | "
                     f"{fmt(r['carve1_vs_mi'])} | {fmt(r['control_off_vs_mi'])} |")
    lines += ["", "Reducer growth criterion, generated per scenario from the ACTUAL intervals: "
              "(1) the candidate / sefer[feature_off] 95% upper CI must be < 1 AND (2) the "
              "sefer[feature_off] / mi control 95% interval must include 1. No single global "
              "cause is asserted; the outcomes below are computed, not hand-authored. In the "
              f"after-PR-512 data, criterion (1) passes in: {', '.join(after_pass_1) or 'none'}; "
              f"the control condition (2) passes in: {', '.join(after_pass_2) or 'none'}.", "",
              "| Scenario | (1) candidate / sefer[feature_off] 95% upper CI < 1 | "
              "(2) sefer[feature_off] / mi control 95% interval includes 1 | "
              "Overall reducer growth criterion |",
              "|---|---|---|---|"]
    for cell in cells:
        c1, c2, overall = criterion_cell(cell)
        lines.append(f"| {cell['scenario']} | {c1} | {c2} | {overall} |")
    lines += ["", "| Scenario | Arm (binary mode) | Median peak RSS (exact bytes) | Median peak RSS (MiB) | "
              "Median RSS ratio (arm bytes / feature-off sefer bytes) | Median RSS delta "
              "(arm - feature-off sefer, MiB) | breach (ratio > 1.10 AND delta > 64 MiB) |",
              "|---|---|---:|---:|---:|---:|---|"]
    for cell in cells:
        off = cell["rss_bytes"][OFF]
        for pair in p419_slot_reducer.ARMS:
            b = cell["rss_bytes"][pair]
            ratio, delta = b / off, (b - off) / MIB
            breach = ("YES" if (cell["kind"] == "small" and dual(ratio, delta)) else
                      "no" if cell["kind"] == "small" else "n/a guard")
            lines.append(f"| {cell['scenario']} | {pair[1]} ({pair[0]}) | {int(b)} | "
                         f"{b / MIB:.4f} | {ratio:.6f} | {delta:.4f} | {breach} |")
    lines += ["", "| Scenario | sefer[feature_off] / mi[feature_on] median RSS ratio "
              "(exact bytes, unrounded) | Median RSS delta (sefer[feature_off] - mi[feature_on], MiB) | "
              "sefer-vs-mi dual rule outcome (ratio > 1.10 AND delta > 64 MiB) |",
              "|---|---:|---:|---|"]
    for cell in cells:
        rel = cell["relations"]["off_sefer_vs_mi"]
        outcome = (f"ratio > 1.10 AND delta > 64 MiB: {truth(rel['breach'])}" if cell["kind"] == "small"
                   else f"n/a guard (ratio > 1.10 AND delta > 64 MiB: {truth(rel['breach'])})")
        lines.append(f"| {cell['scenario']} | {rel['ratio']:.6f} | {rel['delta_mib']:.4f} | {outcome} |")
    lines += ["", "True-arm timed-window activation values below are "
              "`carve_first_blocks_before_first_discovery`, one value per rep 1 through 12; every "
              "small-scenario value must be positive (activation oracle, enforced fail-closed by "
              "the existing slot validator). Guard scenarios impose no activation requirement.", "",
              "| Scenario | True-arm timed-window delta by rep 1..12 | activation_ok | "
              "Existing validator complete verdict |", "|---|---|---|---|"]
    for cell in cells:
        values = ", ".join(str(v) for v in cell["activation"])
        ok = "n/a guard" if cell["activation_ok"] is None else truth(cell["activation_ok"])
        lines.append(f"| {cell['scenario']} | `{values}` | {ok} | `{cell['verdict']}` |")
    lines += ["", HISTORY_NOTE, "",
              "Before-PR-512 vs after-PR-512 comparison for the key timing ratios and the "
              "sefer-vs-mi median peak-RSS memory relation (ratio = sefer[feature_off] / "
              "mi[feature_on] median RSS; delta = sefer[feature_off] minus mi[feature_on] median "
              "RSS, MiB; both computed from exact peak_rss byte medians on each archive). "
              "Before-PR-512 values are read from the archived original cells in "
              "`docs/perf/p419/results/` through the SAME P419 slot reducer (never hard-coded); "
              "after-PR-512 values come from `results_recheck_20261213/`.", "",
              f"| Scenario | Ratio | {BEFORE_LABEL} (ratio; 95% CI) | {AFTER_LABEL} (ratio; 95% CI) |",
              "|---|---|---:|---:|"]
    for after, before in zip(cells, before_cells):
        require(after["scenario"] == before["scenario"],
                "scenario order mismatch between after-PR-512 and before-PR-512 cells")
        for key, label in (("primary", "sefer_carve1[feature_on] / sefer[feature_off] (candidate / baseline)"),
                           ("carve1_vs_carve0", "sefer_carve1[feature_on] / sefer_carve0[feature_on] (flag alone)"),
                           ("carve1_vs_mi", "sefer_carve1[feature_on] / mi[feature_on] (context)")):
            lines.append(f"| {before['scenario']} | {label} | "
                         f"{fmt(before['reduced']['ratios'][key])} | {fmt(after['reduced']['ratios'][key])} |")
        before_rel = before["relations"]["off_sefer_vs_mi"]
        after_rel = after["relations"]["off_sefer_vs_mi"]
        lines.append(f"| {before['scenario']} | sefer[feature_off] / mi[feature_on] median peak-RSS "
                     f"ratio (memory) | {before_rel['ratio']:.6f} ({before_rel['delta_mib']:+.4f} MiB) | "
                     f"{after_rel['ratio']:.6f} ({after_rel['delta_mib']:+.4f} MiB) |")
    lines += [END]
    return "\n".join(lines) + "\n"


def extract_block_bytes(data, label):
    """Find EXACTLY one generated block in raw bytes; return its bytes,
    INCLUDING the END marker line's own line ending (`\\r\\n` or `\\n`).
    Fail closed if the END marker is not followed by an allowed line ending."""
    begin_b, end_b = BEGIN.encode("utf-8"), END.encode("utf-8")
    begins = [m.start() for m in re.finditer(re.escape(begin_b), data)]
    ends = [m.start() for m in re.finditer(re.escape(end_b), data)]
    require(len(begins) == 1, f"{label}: expected exactly one BEGIN marker, found {len(begins)}")
    require(len(ends) == 1, f"{label}: expected exactly one END marker, found {len(ends)}")
    require(ends[0] > begins[0], f"{label}: END marker precedes BEGIN marker")
    end_off = ends[0] + len(end_b)
    tail = data[end_off:end_off + 2]
    if tail.startswith(b"\r\n"):
        end_off += 2
    elif tail.startswith(b"\n"):
        end_off += 1
    else:
        fail(f"{label}: END marker is not followed by an allowed line ending "
             f"(expected '\\r\\n' or '\\n', got {tail!r})")
    return data[begins[0]:end_off]


def check_report(report_path, stdout_bytes):
    """Byte-only check; NEVER writes anything. Verifies (1) exactly one
    generated block in the report and in the companion, (2) report block
    bytes == companion block bytes, (3) companion file bytes == the freshly
    computed digest stdout bytes (four status lines + block). Prints
    'byte-identical' only after all byte comparisons succeeded."""
    report = pathlib.Path(report_path)
    if not report.is_file():
        fail(f"{report}: report file missing for --check-report")
    report_data = report.read_bytes()
    companion = MD_PATH.read_bytes() if MD_PATH.is_file() else b""
    require(MD_PATH.is_file(), f"{MD_PATH}: companion file missing for --check-report")
    report_block = extract_block_bytes(report_data, str(report))
    companion_block = extract_block_bytes(companion, MD_PATH.name)
    require(report_block == companion_block,
            f"{report}: generated block bytes differ from the companion block bytes")
    require(companion == stdout_bytes,
            f"{MD_PATH}: companion file bytes differ from the freshly generated "
            f"digest stdout bytes ({len(companion)} vs {len(stdout_bytes)})")
    rel_report = report.resolve().relative_to(_HERE.parent.parent)
    rel_md = MD_PATH.relative_to(_HERE.parent.parent)
    print(f"OK: {rel_report}: generated block is byte-identical to the {rel_md} block "
          f"({len(report_block)} bytes), and the companion file is byte-identical to the "
          f"freshly generated digest stdout ({len(stdout_bytes)} bytes: 4 status lines + block)")


def main():
    argv = [arg for arg in sys.argv[1:] if arg == "--check-report"]
    check_mode = bool(argv)
    check_arg = sys.argv[sys.argv.index("--check-report") + 1] if check_mode and \
        sys.argv.index("--check-report") + 1 < len(sys.argv) else None
    if check_mode and not check_arg:
        sys.exit("usage: p419_recheck_digest.py --check-report REPORT.md")

    json_negative_controls()

    for archive in (RECHECK_ARCHIVE, BEFORE_ARCHIVE):
        require(archive.is_dir(), f"archive missing: {archive}")
        present = {item.name for item in archive.iterdir() if item.is_dir()}
        require(present == set(SCENARIOS),
                f"{archive}: must contain exactly the seven scenario directories, got {sorted(present)}")

    before_cells = [collect(BEFORE_ARCHIVE, scenario, with_validator=False,
                            commit_prefix=BEFORE_COMMIT_PREFIX) for scenario in SCENARIOS]
    cells = [collect(RECHECK_ARCHIVE, scenario, with_validator=True,
                     commit_prefix=AFTER_COMMIT_PREFIX) for scenario in SCENARIOS]
    for group in (cells, before_cells):
        require(len({cell["commit"] for cell in group}) == 1,
                "cells within one archive run at differing slot commits; refusing to summarize")
    for cell in cells + before_cells:
        cell["relations"] = rss_relations(cell)
        cell["criterion"] = criterion_outcome(cell)

    # Independent exact-RSS assertion on the after-PR-512 regrow cell: the
    # off-sefer/mi relation must correspond to 693043200 / 617355264 bytes
    # (ratio ~1.1226, delta ~72.2 MiB) with the dual-rule breach exactly true.
    regrow = next(c for c in cells if c["scenario"] == "regrow")
    regrow_rel = regrow["relations"]["off_sefer_vs_mi"]
    require(regrow["rss_bytes"][OFF] == 693043200 and regrow["rss_bytes"][MI] == 617355264,
            f"regrow: off-sefer/mi median bytes {regrow['rss_bytes'][OFF]} / "
            f"{regrow['rss_bytes'][MI]} do not match the asserted 693043200 / 617355264")
    require(abs(regrow_rel["ratio"] - 693043200 / 617355264) < 1e-12 and
            1.1226 < regrow_rel["ratio"] < 1.1227,
            f"regrow: off-sefer/mi ratio {regrow_rel['ratio']!r} is not ~1.1226")
    require(abs(regrow_rel["delta_mib"] - 72.181640625) < 1e-9,
            f"regrow: off-sefer/mi delta {regrow_rel['delta_mib']!r} MiB is not ~72.2 MiB")
    require(regrow_rel["breach"] is True, "regrow: off-sefer/mi dual-rule breach must be true")

    block = render_markdown(cells, before_cells)
    status_lines = [
        "P419 recheck digest: validated 7 recheck jobs (5 small / 2 guard), "
        "48 raw records/job, 4 smoke rows/job, 12 reps x 4 arms per job; "
        "existing P419 slot validator and slot reducer called on every recheck cell (reducer "
        "for paired time intervals only); before-PR-512 comparison values read from "
        "docs/perf/p419/results/ through the same reducer.",
        "Fail-closed checks passed: strict JSON (duplicate keys and NaN/Infinity/-Infinity "
        "constants rejected; negative controls ran and rejected all three), binary hash "
        "sidecars, build_identity mapping, activation oracle on the five small scenarios, "
        "exact peak_rss byte-median dual rule ratio > 1.10 AND delta > 64 MiB with independent "
        "median/relation recalculation (after-PR-512 regrow off-sefer/mi asserted at "
        "693043200 / 617355264 bytes, ratio ~1.1226, delta ~72.2 MiB, breach true).",
        f"CSV: {CSV_PATH.name}",
        f"Generated Markdown (companion; exact digest stdout bytes: these 4 status lines "
        f"followed by the generated block): {MD_PATH.name}",
    ]
    stdout_bytes = ("\n".join(status_lines) + "\n" + block).encode("utf-8")

    if check_mode:
        check_report(check_arg, stdout_bytes)
        return
    write_csv(cells)
    MD_PATH.write_bytes(stdout_bytes)
    sys.stdout.buffer.write(stdout_bytes)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        main()
    except (DigestError, OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"p419_recheck_digest: {error}")
