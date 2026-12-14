"""P410 recheck digest: validate and summarize the committed recheck archive.

Standard library only. Never runs a benchmark, never invokes cargo, never
touches the network. Every number it reports comes from the committed recheck
archive under `docs/perf/p410/recheck/`, and the paired statistics are taken
from the EXISTING `docs/perf/p410/p410_slot_reducer.py` (imported, not
copied). The digest additionally recomputes the same estimator and asserts it
reproduces the reducer's printed rows at displayed precision, so the reducer
stays the source of truth.

Default mode rewrites exactly one generated block inside
`docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS.md` (between the markers)
and the companion summary CSV; running it twice changes nothing. All report,
CSV and reduced/archived summary comparisons use `read_bytes()` and require
LF-only text: a CR byte fails closed instead of being newline-normalized, and
the archive check rejects every unexpected or unmanifested file.

  python -B -I docs/perf/p410/p410_recheck_digest.py
  python -B -I docs/perf/p410/p410_recheck_digest.py --print
  python -B -I docs/perf/p410/p410_recheck_digest.py --check-report PATH
  python -B -I docs/perf/p410/p410_recheck_digest.py --selftest

Exit status is non-zero on any fail-closed condition: a manifest hash/byte
mismatch, an unexpected or missing archived file, a validator failure, a
reducer/archive summary mismatch, an identity/host/smoke inconsistency, or a
generated-block difference.
"""

import argparse
import contextlib
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "recheck"
MANIFEST = ARCHIVE / "manifest.sha256"
REPORT = ROOT / "docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS.md"
CSV_PATH = ROOT / "docs/perf/P410_REALLOC_MOVE_THP_MIN_RECHECK_RESULTS_summary.csv"
FIRST_CSV = ROOT / "docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS_summary.csv"

BEGIN = "<!-- BEGIN GENERATED P410 RECHECK (docs/perf/p410/p410_recheck_digest.py, verbatim) -->"
END = "<!-- END GENERATED P410 RECHECK -->"

SLOT_COMMIT = "c4571b7f5f78a2084a670667947b7fc9fae98035"
BASE_COMMIT = "dc52e4996754c077eb25d5c45d0d3ebaebf3f086"
TIMING_RUN = "49257910848"
GUARD_RUN = "49257918748"
BRANCH = "p410-slot-recheck-20261214"
CARGO_LOCK_SHA256 = "d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4"
RAW_GZ_LIMIT = 200 * 1024
MIB = 1024 * 1024

TIMING_ARMS = ["sefer", "sefer_rmmin1", "sefer_rm1", "mi"]
GUARD_ARMS = ["sefer", "sefer_rmmin1", "mi"]
TIMING_SCENARIOS = ["realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"]
GUARD_SCENARIOS = ["large", "large_dense", "wild", "phase", "vecgrow"]
JOBS = ([("timing", scenario) for scenario in TIMING_SCENARIOS]
        + [("guard", scenario) for scenario in GUARD_SCENARIOS])
TIMING_FILES = ["bin.sha256", "machine.txt", "p410_summary.md", "smoke.jsonl", "status.txt"]
GUARD_FILES = ["bin.sha256", "libmimalloc-sys.txt", "machine.txt", "p410_summary.md",
               "smoke.txt", "status.txt"]
# Host CPU strings the source machine.txt files must carry for each job.
EXPECTED_CPU = {
    ("timing", "realloc_x2_cold"): "AMD EPYC 7763 64-Core Processor (4 logical cores)",
    ("timing", "realloc_x2_warm"): "AMD EPYC 7763 64-Core Processor (4 logical cores)",
    ("timing", "realloc_x1p25"): "AMD EPYC 9V45 96-Core Processor (4 logical cores)",
    ("guard", "large"): "AMD EPYC 9V74 80-Core Processor (4 logical cores)",
    ("guard", "large_dense"): "AMD EPYC 9V74 80-Core Processor (4 logical cores)",
    ("guard", "wild"): "AMD EPYC 9V74 80-Core Processor (4 logical cores)",
    ("guard", "phase"): "AMD EPYC 7763 64-Core Processor (4 logical cores)",
    ("guard", "vecgrow"): "AMD EPYC 9V45 96-Core Processor (4 logical cores)",
}


def fail(message):
    raise SystemExit("P410 recheck digest: " + message)


def require(condition, message):
    if not condition:
        fail(message)


def fmt(x, digits=4):
    return f"{x:.{digits}f}"


def yes_no(value):
    if value == "true":
        return "yes"
    if value == "false":
        return "no"
    return value


def field(text, label):
    match = re.search(rf"^{re.escape(label)}:\s*(.*?)\s*$", text, re.M)
    return match.group(1) if match else ""


def load_module(module_name, filename):
    path = HERE / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    require(spec is not None and spec.loader is not None, f"cannot import {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def job_dir(kind, scenario):
    run = TIMING_RUN if kind == "timing" else GUARD_RUN
    return ARCHIVE / f"{kind}-{scenario}-{run}"


def expected_files(kind):
    return list(TIMING_FILES if kind == "timing" else GUARD_FILES)


def raw_name(job_path):
    if (job_path / "raw.jsonl.gz").is_file():
        return "raw.jsonl.gz"
    require((job_path / "raw.jsonl").is_file(), f"{job_path.name}: missing raw payload")
    return "raw.jsonl"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_lf_bytes(path, label):
    """Read a file as exact bytes, rejecting any CR byte.

    Every byte comparison in this digest is done on `read_bytes()`, never on
    text that a newline translation could normalize. A CR byte means CRLF or
    bare-CR line endings, which are rejected rather than silently converted.
    """
    data = Path(path).read_bytes()
    if b"\r" in data:
        fail(f"{label}: carriage-return byte present; CRLF/CR is not accepted in a byte-exact file")
    return data


def block_pattern():
    return re.escape(BEGIN.encode("utf-8")) + b"\n(.*?)\n" + re.escape(END.encode("utf-8"))


def extract_block_bytes(report_bytes):
    """Strict byte block extractor: whole file must already be LF-only."""
    match = re.search(block_pattern(), report_bytes, re.S)
    require(match is not None, "generated report block markers absent")
    return match.group(1)


def check_report_bytes(report_bytes, block_bytes):
    """Require LF-only report bytes whose generated block is byte-identical."""
    require(b"\r" not in report_bytes,
            "report: carriage-return byte present; CRLF/CR is not accepted byte-exactly")
    block = extract_block_bytes(report_bytes)
    require(block == block_bytes, "generated report block differs from fresh digest")
    return block


def replace_block(report_bytes, block_bytes):
    match = re.search(block_pattern(), report_bytes, re.S)
    require(match is not None, "report markers absent")
    return report_bytes[:match.start(1)] + block_bytes + report_bytes[match.end(1):]


# A workspace/absolute-path detector for archived artifacts and generated
# output. It is deliberately structural (no literal environment path is
# stored in this file): an absolute POSIX path with at least two segments,
# or a Windows drive-letter prefix at a token boundary. The repository-copy
# redaction marker `<ci-workspace>/...` is not an absolute path and does not
# match.
WORKSPACE_PATTERNS = [
    re.compile(rb"(?<![A-Za-z0-9>])/[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+"),
    re.compile(rb"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"),
]


def find_workspace_paths(data):
    """Return the sorted unique matches (bytes) of workspace/absolute paths."""
    found = set()
    for pattern in WORKSPACE_PATTERNS:
        found.update(match.group(0) for match in pattern.finditer(data))
    return sorted(found)


def require_no_workspace_paths(data, label):
    found = find_workspace_paths(data)
    # Never echo the matched bytes: the message itself must stay path-free.
    require(not found, f"{label}: {len(found)} workspace/absolute path match(es) present")


def raw_bytes(job_path):
    name = raw_name(job_path)
    data = (job_path / name).read_bytes()
    if name.endswith(".gz"):
        return gzip.decompress(data)
    return data


# ---------------------------------------------------------------------------
# Archive + manifest integrity
# ---------------------------------------------------------------------------

def parse_manifest(text):
    """Return {relpath: {sha256, bytes, decoded_sha256?, decoded_bytes?}}."""
    rows, comments = {}, []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("#"):
            comments.append(line)
            continue
        tokens = line.split()
        entry = {}
        for token in tokens:
            require("=" in token, f"manifest token without '=': {token!r}")
            key, value = token.split("=", 1)
            entry[key] = value
        for key in ("sha256", "bytes", "path"):
            require(key in entry, f"manifest row missing {key}: {line!r}")
        path = entry["path"]
        require(path not in rows, f"manifest lists {path} twice")
        rows[path] = entry
    return rows, comments


def verify_archive():
    require(MANIFEST.is_file(), "archive manifest absent")
    require_no_workspace_paths(MANIFEST.read_bytes(), "archive manifest")
    rows, comments = parse_manifest(read_lf_bytes(MANIFEST, "archive manifest").decode("utf-8"))
    require(comments, "manifest carries no provenance header")
    header_text = "\n".join(comments)
    require(SLOT_COMMIT in header_text, "manifest slot commit missing")
    require(BASE_COMMIT in header_text, "manifest base commit missing")
    require(BRANCH in header_text, "manifest branch missing")
    require(TIMING_RUN in header_text and GUARD_RUN in header_text, "manifest run ids missing")

    on_disk_dirs = sorted(p.name for p in ARCHIVE.iterdir() if p.is_dir())
    wanted_dirs = sorted(f"{kind}-{scenario}-{(TIMING_RUN if kind == 'timing' else GUARD_RUN)}"
                         for kind, scenario in JOBS)
    require(on_disk_dirs == wanted_dirs, f"archive job dirs {on_disk_dirs} != expected {wanted_dirs}")
    # The archive root itself may carry nothing beyond the manifest and the
    # exact expected job directories.
    root_entries = sorted(p.name for p in ARCHIVE.iterdir())
    require(root_entries == sorted(["manifest.sha256"] + wanted_dirs),
            f"archive root entries {root_entries} != manifest + expected job dirs")

    expected_paths = set()
    job_manifest = {}
    for kind, scenario in JOBS:
        folder = job_dir(kind, scenario)
        present = sorted(p.name for p in folder.iterdir())
        # Exactly one raw representation is selected: when `raw.jsonl.gz` is
        # chosen a sibling `raw.jsonl` (and the reverse) is an unexpected file
        # and is rejected, as is any other unmanifested entry.
        names = expected_files(kind) + [raw_name(folder)]
        require(present == sorted(names),
                f"{folder.name}: file set {present} != expected {sorted(names)}")
        for name in names:
            expected_paths.add(f"{folder.name}/{name}")
        job_manifest[(kind, scenario)] = names
    require(set(rows) == expected_paths,
            f"manifest/disk set mismatch: missing {sorted(expected_paths - set(rows))}, "
            f"extra {sorted(set(rows) - expected_paths)}")

    for relpath, entry in rows.items():
        require(":" not in relpath and not relpath.startswith(("/", "\\")) and ".." not in relpath.split("/"),
                f"manifest path is absolute or unsafe: {relpath}")
        path = ARCHIVE / relpath
        require(path.is_file(), f"manifest path missing on disk: {relpath}")
        data = path.read_bytes()
        require(str(len(data)) == entry["bytes"], f"{relpath}: byte size {len(data)} != manifest {entry['bytes']}")
        require(sha256(data) == entry["sha256"], f"{relpath}: SHA-256 mismatch")
        if relpath.endswith(".gz"):
            require("decoded_sha256" in entry and "decoded_bytes" in entry, f"{relpath}: missing decoded fields")
            decoded = gzip.decompress(data)
            require(str(len(decoded)) == entry["decoded_bytes"], f"{relpath}: decoded size mismatch")
            require(sha256(decoded) == entry["decoded_sha256"], f"{relpath}: decoded SHA-256 mismatch")
            require(len(decoded) > RAW_GZ_LIMIT, f"{relpath}: gzip used below the 200 KiB policy threshold")
            require_no_workspace_paths(decoded, f"{relpath} (decoded)")
        else:
            require("decoded_sha256" not in entry and "decoded_bytes" not in entry,
                    f"{relpath}: decoded fields on a non-gzip file")
            if relpath.endswith("raw.jsonl"):
                require(len(data) <= RAW_GZ_LIMIT, f"{relpath}: uncompressed raw above the 200 KiB policy threshold")
            require_no_workspace_paths(data, relpath)
        # Gzip must be byte-reproducible: recompressing the decoded payload
        # (mtime 0, no name field, level 9) must reproduce the stored bytes.
        if relpath.endswith(".gz"):
            repro = gzip.compress(gzip.decompress(data), compresslevel=9, mtime=0)
            require(repro == data, f"{relpath}: gzip bytes are not reproducible")
    return rows


# ---------------------------------------------------------------------------
# Per-job artifact checks
# ---------------------------------------------------------------------------

def parse_machine(text):
    return {key: field(text, key) for key in
            ("kind", "scenario", "git HEAD", "rustc", "kernel", "cpu",
             "Cargo.lock SHA-256")}


def check_machine(kind, scenario, job_path):
    text = (job_path / "machine.txt").read_text(encoding="utf-8")
    info = parse_machine(text)
    require(info["kind"] == kind, f"{job_path.name}: machine kind {info['kind']!r}")
    require(info["scenario"] == scenario, f"{job_path.name}: machine scenario {info['scenario']!r}")
    require(info["git HEAD"] == SLOT_COMMIT, f"{job_path.name}: HEAD {info['git HEAD']!r} != slot commit")
    require(info["cpu"] == EXPECTED_CPU[(kind, scenario)],
            f"{job_path.name}: CPU {info['cpu']!r} != expected {EXPECTED_CPU[(kind, scenario)]!r}")
    require(bool(info["rustc"]), f"{job_path.name}: rustc missing")
    require(info["Cargo.lock SHA-256"].split()[0] == CARGO_LOCK_SHA256,
            f"{job_path.name}: Cargo.lock SHA-256 mismatch")
    require("THP enabled:" in text, f"{job_path.name}: THP mode not recorded")
    if kind == "timing":
        require("Linux" in info["kernel"], f"{job_path.name}: kernel host string missing")
    else:
        require(info["kernel"] == "", f"{job_path.name}: guard machine records an unexpected kernel line")
    return info


def check_bin(job_path, kind):
    text = (job_path / "bin.sha256").read_text(encoding="utf-8").strip().splitlines()
    require(len(text) == 1, f"{job_path.name}: bin.sha256 must carry one line")
    match = re.match(r"^([0-9a-f]{64})\s+(\S+)$", text[0])
    require(match is not None, f"{job_path.name}: bin.sha256 shape")
    binary = match.group(2)
    require(":" not in binary, f"{job_path.name}: bin.sha256 carries an absolute path")
    require(binary.endswith("bin/judge" if kind == "timing" else "bin/vj"),
            f"{job_path.name}: unexpected binary path {binary!r}")


def check_status(job_path):
    size = (job_path / "status.txt").stat().st_size
    # Artifact convention only: an empty status file accompanies a dispatched
    # job. The CI step writes it BEFORE the smoke phase and workflow artifact
    # upload also runs on failures, so emptiness is not proof that the job or
    # the run concluded successfully, and this digest infers nothing from it.
    require(size == 0, f"{job_path.name}: status.txt is not empty ({size} bytes)")


def read_smoke(job_path, kind):
    name = "smoke.jsonl" if kind == "timing" else "smoke.txt"
    lines = [line for line in (job_path / name).read_text(encoding="utf-8").splitlines() if line.strip()]
    arms = TIMING_ARMS if kind == "timing" else GUARD_ARMS
    require(len(lines) == len(arms), f"{job_path.name}: {len(lines)} smoke records for {len(arms)} arms")
    records = []
    for line in lines:
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            fail(f"{job_path.name}: smoke record is not JSON: {exc}")
    return records


def check_smoke_consistency(kind, scenario, job_path, raw_by):
    smoke = read_smoke(job_path, kind)
    arms = TIMING_ARMS if kind == "timing" else GUARD_ARMS
    require(sorted(record.get("arm") for record in smoke) == sorted(arms),
            f"{job_path.name}: smoke arm set mismatch")
    for record in smoke:
        require(record.get("scenario") == scenario, f"{job_path.name}: smoke scenario mismatch")
        require(isinstance(record.get("ops"), int) and record["ops"] > 0,
                f"{job_path.name}: smoke ops invalid")
        require(isinstance(record.get("checksum"), int), f"{job_path.name}: smoke checksum invalid")
        arm = record["arm"]
        for rep in range(1, (40 if kind == "timing" else 10) + 1):
            measured = raw_by[(rep, arm)]
            require(measured["checksum"] == record["checksum"],
                    f"{job_path.name}: root/ smoke checksum mismatch rep={rep} arm={arm}")
            require(measured["ops"] == record["ops"],
                    f"{job_path.name}: root/ smoke ops mismatch rep={rep} arm={arm}")


def check_guard_dependency(job_path):
    text = (job_path / "libmimalloc-sys.txt").read_text(encoding="utf-8")
    require("libmimalloc-sys v0.1.49" in text, f"{job_path.name}: mimalloc dependency version absent")
    require("mimalloc v0.1.52" in text, f"{job_path.name}: mimalloc version absent")


# ---------------------------------------------------------------------------
# Reduction (reducer is the source of truth)
# ---------------------------------------------------------------------------

def parse_reducer_output(text):
    ratios, rss = {}, {}
    for line in text.splitlines():
        match = re.match(r"^\|\s*([^|/]+/[^|]+?)\s*\|\s*([0-9.]+) \[([0-9.]+);\s*([0-9.]+)\]\s*\|\s*(.+?)\s*\|$", line)
        if match:
            ratios[match.group(1).strip()] = {
                "point": float(match.group(2)),
                "low": float(match.group(3)),
                "high": float(match.group(4)),
                "flag": match.group(5).strip(),
            }
            continue
        match = re.match(r"^\|\s*(sefer|sefer_rmmin1|sefer_rm1|mi)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*(-?[0-9.]+)\s*\|\s*(YES|no)\s*\|$", line)
        if match:
            rss[match.group(1)] = {
                "median_mib": float(match.group(2)),
                "ratio": float(match.group(3)),
                "delta_mib": float(match.group(4)),
                "breach": match.group(5) == "YES",
            }
    return ratios, rss


def reduce_job(validator, reducer, kind, scenario, unpacked_path, temp_dir):
    reps = 40 if kind == "timing" else 10
    sink = io.StringIO()
    try:
        with contextlib.redirect_stdout(sink):
            validator.validate(str(unpacked_path), scenario, kind, reps)
    except SystemExit as exc:
        fail(f"validator rejected {kind}/{scenario}: {exc}")
    out_path = Path(temp_dir) / f"{kind}-{scenario}.md"
    with contextlib.redirect_stdout(io.StringIO()):
        reducer.reduce_timing(str(unpacked_path), str(out_path), scenario, kind)
    summary_bytes = read_lf_bytes(out_path, f"reducer output {kind}/{scenario}")
    ratios, rss = parse_reducer_output(summary_bytes.decode("utf-8"))
    require(ratios and rss, f"reducer output unparsable for {kind}/{scenario}")
    return summary_bytes, ratios, rss


# ---------------------------------------------------------------------------
# Independent recomputation (asserted against the reducer, never instead of it)
# ---------------------------------------------------------------------------

def metric(record, metric_name):
    if metric_name == "realloc_wall_ns_per_op":
        return record["realloc_counters"]["realloc_wall_ns"] / record["ops"]
    if metric_name == "root_ns_per_op":
        return record["ns_per_op"]
    raise ValueError(metric_name)


def ratio_ci(records, numerator, denominator, metric_name, reps, tcrit):
    logs = [math.log(metric(records[(rep, numerator)], metric_name)
                     / metric(records[(rep, denominator)], metric_name))
            for rep in range(1, reps + 1)]
    mean = statistics.fmean(logs)
    half = tcrit * statistics.stdev(logs) / math.sqrt(reps)
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def collect_job(validator, reducer, kind, scenario):
    folder = job_dir(kind, scenario)
    info = check_machine(kind, scenario, folder)
    check_bin(folder, kind)
    check_status(folder)
    if kind == "guard":
        check_guard_dependency(folder)
    records = [json.loads(line) for line in raw_bytes(folder).decode("utf-8").splitlines() if line.strip()]
    reps = 40 if kind == "timing" else 10
    arms = TIMING_ARMS if kind == "timing" else GUARD_ARMS
    require(len(records) == reps * len(arms), f"{folder.name}: raw record count")
    by = {(row["rep"], row["arm"]): row for row in records}
    require(len(by) == reps * len(arms), f"{folder.name}: duplicate (rep, arm)")
    check_smoke_consistency(kind, scenario, folder, by)

    with tempfile.TemporaryDirectory(prefix="p410-recheck-") as temp:
        unpacked = Path(temp) / "raw.jsonl"
        unpacked.write_bytes(raw_bytes(folder))
        summary_bytes, ratios, rss = reduce_job(validator, reducer, kind, scenario, unpacked, temp)
    archived_bytes = read_lf_bytes(folder / "p410_summary.md",
                                   f"{folder.name}: archived p410_summary.md")
    require(summary_bytes == archived_bytes,
            f"{folder.name}: archived p410_summary.md bytes differ from a fresh reducer run")

    tcrit = reducer.TCRIT_DF39 if reps == 40 else reducer.TCRIT_DF9
    primary = "realloc_wall_ns_per_op" if kind == "timing" else "root_ns_per_op"
    diagnostic = "root_ns_per_op" if kind == "timing" else "realloc_wall_ns_per_op"
    pairs = [("sefer_rmmin1", "sefer"), ("sefer_rmmin1", "mi"), ("sefer_rm1", "sefer")]
    if kind == "guard" and scenario != "large_dense":
        pairs = [("sefer_rmmin1", "sefer")]
    elif kind == "guard":
        pairs = [("sefer_rmmin1", "sefer"), ("sefer_rmmin1", "mi")]
    comparisons = {}
    for num, den in pairs:
        key = f"{num}/{den}"
        printed = ratios.get(key)
        require(printed is not None, f"{folder.name}: reducer row {key} missing")
        point, low, high = ratio_ci(by, num, den, primary, reps, tcrit)
        require((fmt(point), fmt(low), fmt(high))
                == (fmt(printed["point"]), fmt(printed["low"]), fmt(printed["high"])),
                f"{folder.name}: independent recomputation disagrees with the reducer row {key}")
        comparisons[(num, den, primary)] = {
            "point": point, "low": low, "high": high, "flag": printed["flag"],
            "source": "reducer",
        }
        dpoint, dlow, dhigh = ratio_ci(by, num, den, diagnostic, reps, tcrit)
        comparisons[(num, den, diagnostic)] = {
            "point": dpoint, "low": dlow, "high": dhigh, "flag": "diagnostic",
            "source": "recomputed",
        }
    if kind == "timing":
        require("sefer/mi" in ratios, f"{folder.name}: reducer sefer/mi row missing")
        pair = ("sefer", "mi")
        point, low, high = ratio_ci(by, pair[0], pair[1], primary, reps, tcrit)
        printed = ratios["sefer/mi"]
        require((fmt(point), fmt(low), fmt(high))
                == (fmt(printed["point"]), fmt(printed["low"]), fmt(printed["high"])),
                f"{folder.name}: independent recomputation disagrees with the reducer row sefer/mi")
        comparisons[(pair[0], pair[1], primary)] = {
            "point": point, "low": low, "high": high, "flag": printed["flag"], "source": "reducer"}
        dpoint, dlow, dhigh = ratio_ci(by, pair[0], pair[1], diagnostic, reps, tcrit)
        comparisons[(pair[0], pair[1], diagnostic)] = {
            "point": dpoint, "low": dlow, "high": dhigh, "flag": "diagnostic", "source": "recomputed"}

    result = {
        "kind": kind, "scenario": scenario, "dir": folder.name, "info": info,
        "records": by, "reps": reps, "arms": arms, "comparisons": comparisons,
        "rss": rss, "raw_name": raw_name(folder),
    }
    result["activation"] = activation(result)
    return result


def mechanism_delta(job):
    """rmmin1's own advice-attempt total and its thp_advised_bytes_delta minus sefer's.

    The second value is the difference of two observed `thp_advised_bytes_delta`
    record fields, not an attempt count and not an attempt delta.
    """
    rows = job["activation"]
    rmmin, sefer = rows["sefer_rmmin1"], rows["sefer"]
    delta = ""
    if len(rmmin["advised_bytes_values"]) == 1 and len(sefer["advised_bytes_values"]) == 1:
        delta = rmmin["advised_bytes_values"][0] - sefer["advised_bytes_values"][0]
    return rmmin["attempt_total"], delta


def activation(job):
    """Deterministic activation / mechanism aggregates from the raw records."""
    arms = {}
    for arm in job["arms"]:
        applicable = sum(1 for rep in range(1, job["reps"] + 1)
                         if job["records"][(rep, arm)]["realloc_counters"]["realloc_advice_applicable"] is True)
        attempts = [job["records"][(rep, arm)]["realloc_counters"]["realloc_advice_attempts"]
                    for rep in range(1, job["reps"] + 1)]
        numeric = [value for value in attempts if isinstance(value, int)]
        move_attempts = []
        advised = set()
        telemetry_records = 0
        for rep in range(1, job["reps"] + 1):
            record = job["records"][(rep, arm)]
            telemetry = record.get("fresh_advice_telemetry")
            if telemetry:
                telemetry_records += 1
                move_attempts.append(telemetry["realloc_move"]["attempts"])
            advised.add(record.get("thp_advised_bytes_delta"))
        arms[arm] = {
            "applicable_records": applicable,
            "attempt_total": sum(numeric) if numeric else None,
            "attempt_null_records": job["reps"] - len(numeric),
            "telemetry_records": telemetry_records,
            "move_attempts_total": sum(move_attempts) if telemetry_records else None,
            "advised_bytes_values": sorted(value for value in advised if isinstance(value, int)),
        }
    rmmin = arms["sefer_rmmin1"]
    rmmin_attempts = [job["records"][(rep, "sefer_rmmin1")]["realloc_counters"]["realloc_advice_attempts"]
                      for rep in range(1, job["reps"] + 1)]
    rmmin_applicable = [job["records"][(rep, "sefer_rmmin1")]["realloc_counters"]["realloc_advice_applicable"]
                        for rep in range(1, job["reps"] + 1)]
    if job["scenario"] in ("realloc_x2_cold", "realloc_x2_warm"):
        require(rmmin["applicable_records"] == job["reps"], f"{job['dir']}: x2 applicable oracle")
        require(rmmin["attempt_total"] == job["reps"], f"{job['dir']}: x2 attempt oracle")
        require(all(value == 1 for value in rmmin_attempts), f"{job['dir']}: x2 per-record attempt oracle")
        require(all(value is True for value in rmmin_applicable),
                f"{job['dir']}: x2 per-record applicability oracle")
    if job["scenario"] == "realloc_x1p25":
        require(rmmin["applicable_records"] == 0, f"{job['dir']}: x1p25 applicable oracle")
        require(rmmin["attempt_total"] == 0, f"{job['dir']}: x1p25 attempt oracle")
        require(all(value == 0 for value in rmmin_attempts), f"{job['dir']}: x1p25 per-record attempt oracle")
        require(all(value is False for value in rmmin_applicable),
                f"{job['dir']}: x1p25 per-record applicability oracle")
    return arms


# ---------------------------------------------------------------------------
# First-run reference (committed CSV; read-only)
# ---------------------------------------------------------------------------

def read_first_run():
    require(FIRST_CSV.is_file(), "first-run summary CSV absent")
    rows = list(csv.DictReader(FIRST_CSV.read_text(encoding="utf-8").splitlines()))
    first = {}
    for row in rows:
        key = (row["kind"], row["scenario"])
        entry = first.setdefault(key, {"run": row["run"], "head": row["source_commit"],
                                       "base": row["base_commit"], "cpu": row["cpu"],
                                       "kernel": row["kernel"], "reps": int(row["reps"]),
                                       "comparisons": {}, "rss": {}})
        require(entry["run"] == row["run"] and entry["head"] == row["source_commit"],
                f"first-run rows disagree for {key}")
        require(re.match(r"^[0-9a-f]{40}$", row["base_commit"]) is not None,
                f"first-run row base {row['base_commit']!r} is not a 40-hex commit")
        if row["row_type"] == "ratio":
            entry["comparisons"][(row["numerator"], row["denominator"], row["metric"])] = {
                "point": float(row["geometric_mean"]),
                "low": float(row["ci_low"]),
                "high": float(row["ci_high"]),
                "crit": row["owner_upper_le_1"],
            }
        else:
            entry["rss"][row["arm"]] = {
                "median_mib": float(row["median_peak_rss_mib"]),
                "ratio": float(row["rss_ratio_vs_sefer"]),
                "delta_mib": float(row["rss_delta_mib"]),
                "breach": row["dual_rule_breach"] == "true",
            }
    for kind, scenario in JOBS:
        require((kind, scenario) in first, f"first-run CSV lacks {kind}/{scenario}")
    return first


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

ROLE = {
    ("timing", "realloc_x2_warm", "sefer_rmmin1", "sefer"): "timing GO criterion",
    ("timing", "realloc_x2_cold", "sefer_rmmin1", "sefer"): "informational (cold)",
    ("timing", "realloc_x1p25", "sefer_rmmin1", "sefer"): "informational (x1p25)",
    ("timing", None, "sefer_rmmin1", "mi"): "secondary, informational",
    ("timing", None, "sefer_rm1", "sefer"): "rm1 separate evidence",
    ("timing", None, "sefer", "mi"): "context",
    ("guard", None, "sefer_rmmin1", "sefer"): "guard no-regression criterion",
    ("guard", None, "sefer_rmmin1", "mi"): "context (item-162 gap)",
}


def role_for(job, pair):
    kind, scenario = job["kind"], job["scenario"]
    for (rkind, rscenario, rnum, rden), text in ROLE.items():
        if rkind == kind and rnum == pair[0] and rden == pair[1] and rscenario in (None, scenario):
            return text
    return "context"


def is_owner_criterion(job, pair):
    if pair != ("sefer_rmmin1", "sefer"):
        return False
    return job["kind"] == "guard" or job["scenario"] == "realloc_x2_warm"


def criterion_flag(job, pair):
    """Reducer flag for the primary pair; the reducer owns the <= 1.00 test."""
    key = (pair[0], pair[1], "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op")
    comparison = job["comparisons"][key]
    return "yes" if comparison["flag"].startswith("yes") else "no"


def ordered_comparisons(job):
    primary = "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"
    order = [("sefer_rmmin1", "sefer"), ("sefer_rmmin1", "mi"), ("sefer_rm1", "sefer"), ("sefer", "mi")]
    result = []
    for pair in order:
        for name in (primary, "root_ns_per_op" if primary == "realloc_wall_ns_per_op" else "realloc_wall_ns_per_op"):
            key = (pair[0], pair[1], name)
            if key in job["comparisons"]:
                result.append((pair, name, job["comparisons"][key]))
    return result


def generated_block(jobs, first, archive_rows):
    timing = [j for j in jobs if j["kind"] == "timing"]
    guard = [j for j in jobs if j["kind"] == "guard"]
    lines = [
        "### Generated P410 recheck digest (recomputed from the committed recheck archive)", "",
        f"Slot commit `{SLOT_COMMIT}`; base `{BASE_COMMIT}`; timing run `{TIMING_RUN}`; "
        f"guard run `{GUARD_RUN}`; branch `{BRANCH}`.",
        f"Archive manifest `docs/perf/p410/recheck/manifest.sha256`: {len(archive_rows)} stored files, "
        "exact file set matched, every SHA-256 and byte size of the stored copies matched, gzip payloads "
        "decoded to the recorded source bytes, every gzip file recompressed byte-identically, and no "
        "workspace/absolute path occurs in any stored or decoded artifact or in this generated output. "
        "The repository copies of guard `machine.txt` and `libmimalloc-sys.txt` redact the CI workspace path "
        "to `<ci-workspace>/sefer-alloc` (source artifacts unchanged), so those two artifact kinds are not "
        "byte-identical to the source; every other stored artifact is an unmodified byte copy.",
        "All comparisons are paired within one job and one host; jobs use different hosts and are never pooled. "
        "First-run and recheck are different jobs on different hosts; the side-by-side tables below are "
        "descriptive only and no host attribution is made.",
        "The paired statistics use the existing reducer's estimator (`p410_slot_reducer.py`, imported): paired "
        "per-rep log-ratio geometric mean, two-sided Student-t 95%, df = n-1, tcrit 2.022691 (40 pairs) and "
        "2.262157 (10 pairs). The timing primary metric is `realloc_counters.realloc_wall_ns / ops`; the guard "
        "primary metric is root `ns_per_op`. Primary rows are independently recomputed by this digest and "
        "checked equal to the reducer output at displayed precision; diagnostic cross-metric rows are computed "
        "only by this digest with the same estimator and are not checked against the reducer. Times include "
        "bench-internals instrumentation. "
        "RSS medians are the reducer's displayed one-decimal MiB values; the first-run column carries the "
        "first-run CSV's own precision.",
        f"Validator `docs/perf/p410/p410_slot_validator.py` passed fail-closed on all {len(jobs)} archived "
        "raw payloads (record counts, arms, schema, deterministic counters and the timing advice oracle); the "
        "reducer regenerated every archived `p410_summary.md` byte-for-byte.", "",
        "#### Verdict per design criterion (recheck)", "",
        "| role | job | ratio | metric | point [95% interval] | upper <= 1.00 | criterion verdict |",
        "|---|---|---|---|---:|---|---|",
    ]
    verdict = {}
    for job in jobs:
        primary = "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"
        for pair, name, comparison in ordered_comparisons(job):
            if name != primary:
                continue
            role = role_for(job, pair)
            is_criterion = role in ("timing GO criterion", "guard no-regression criterion")
            flag = criterion_flag(job, pair) if is_criterion else "n/a"
            decision = ("met" if flag == "yes" else "not met") if is_criterion else "informational"
            verdict[(job["kind"], job["scenario"], pair, name)] = (flag, decision)
            lines.append(f"| {role} | {job['kind']} / {job['scenario']} / {job['dir'].rsplit('-', 1)[1]} | "
                         f"{pair[0]}/{pair[1]} | {name} | {fmt(comparison['point'])} "
                         f"[{fmt(comparison['low'])}; {fmt(comparison['high'])}] | {flag} | {decision} |")
        for pair, name, comparison in ordered_comparisons(job):
            if name == primary:
                continue
            role = role_for(job, pair) + " (diagnostic)"
            lines.append(f"| {role} | {job['kind']} / {job['scenario']} / {job['dir'].rsplit('-', 1)[1]} | "
                         f"{pair[0]}/{pair[1]} | {name} | {fmt(comparison['point'])} "
                         f"[{fmt(comparison['low'])}; {fmt(comparison['high'])}] | n/a | informational |")

    warm = next(j for j in timing if j["scenario"] == "realloc_x2_warm")
    timing_flag = criterion_flag(warm, ("sefer_rmmin1", "sefer"))
    guard_flags = {j["scenario"]: criterion_flag(j, ("sefer_rmmin1", "sefer")) for j in guard}
    guard_met = [scenario for scenario, flag in guard_flags.items() if flag == "yes"]
    guard_failed = [scenario for scenario, flag in guard_flags.items() if flag != "yes"]
    lines += [
        "",
        f"Timing GO criterion (`sefer_rmmin1/sefer` warm x2 primary upper <= 1.00): **{'MET' if timing_flag == 'yes' else 'NOT MET'}**.",
        f"Guard no-regression criterion (`sefer_rmmin1/sefer` primary upper <= 1.00 on each of the five "
        f"scenarios): **MET on {len(guard_met)} of 5**"
        + (f" ({', '.join(guard_met)})" if guard_met else "")
        + (f"; not met on {', '.join(guard_failed)}" if guard_failed else "") + ".",
        "The dual RSS rule is ratio > 1.10 AND delta > 64 MiB against `sefer` in the same job and arm; "
        "it is applied per job and arm below, and no recheck `sefer_rmmin1` row meets both conditions of "
        "the rule. These are criterion flags only; this digest makes no enablement recommendation.", "",
        "#### Dual RSS rule (recheck, with the first-run value beside it)", "",
        "| job | arm | median peak RSS (MiB) | ratio vs sefer | delta (MiB) | dual-rule breach | first-run median (MiB) | first-run ratio | first-run delta (MiB) | first-run breach |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---|",
    ]
    for job in jobs:
        first_job = first[(job["kind"], job["scenario"])]
        for arm in job["arms"]:
            rss = job["rss"][arm]
            first_rss = first_job["rss"].get(arm)
            require(first_rss is not None, f"first-run RSS row missing for {job['scenario']}/{arm}")
            lines.append(
                f"| {job['kind']} / {job['scenario']} | {arm} | {fmt(rss['median_mib'], 1)} | "
                f"{fmt(rss['ratio'])} | {fmt(rss['delta_mib'], 1)} | {'YES' if rss['breach'] else 'no'} | "
                f"{fmt(first_rss['median_mib'], 1)} | {fmt(first_rss['ratio'])} | "
                f"{fmt(first_rss['delta_mib'], 1)} | {'YES' if first_rss['breach'] else 'no'} |")

    lines += [
        "",
        "#### First run (committed CSV) beside the recheck (different hosts; descriptive only)", "",
        "| role | job | ratio | hosts | recheck CPU | recheck run | recheck point [95% interval] | recheck upper <= 1.00 | first-run CPU | first-run run | first-run point [95% interval] | first-run upper <= 1.00 |",
        "|---|---|---|---|---|---:|---|---|---|---:|---|",
    ]

    def comparison_row(job, pair, role, is_criterion):
        primary = "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"
        current = job["comparisons"][(pair[0], pair[1], primary)]
        current_flag = criterion_flag(job, pair) if is_criterion else "n/a (not a criterion)"
        first_job = first[(job["kind"], job["scenario"])]
        first_row = first_job["comparisons"][(pair[0], pair[1], primary)]
        first_flag = ("yes" if first_row["crit"] == "true" else "no") if is_criterion \
            else "n/a (not a criterion)"
        lines.append(
            f"| {role} | {job['kind']} / {job['scenario']} | {pair[0]}/{pair[1]} | "
            f"different hosts; descriptive only | {job['info']['cpu']} | "
            f"{TIMING_RUN if job['kind'] == 'timing' else GUARD_RUN} | "
            f"{fmt(current['point'])} [{fmt(current['low'])}; {fmt(current['high'])}] | {current_flag} | "
            f"{first_job['cpu']} | {first_job['run']} | "
            f"{fmt(first_row['point'])} [{fmt(first_row['low'])}; {fmt(first_row['high'])}] | "
            f"{first_flag} |")

    for job in jobs:
        comparison_row(job, ("sefer_rmmin1", "sefer"), "primary `sefer_rmmin1/sefer`", True)
        if job["kind"] == "timing" and job["scenario"] == "realloc_x2_warm":
            comparison_row(job, ("sefer_rmmin1", "mi"),
                           "secondary `sefer_rmmin1/mi` (informational; not a GO criterion)", False)
    lines += [
        "",
        "Different hosts between first run and recheck (and across jobs): the figures are shown side by "
        "side and marked `different hosts; descriptive only`. No cause is established for any difference, "
        "and no explanation is inferred; nothing here attributes a difference to the host or to the code. "
        "The role column marks every row; the warm x2 `sefer_rmmin1/mi` row is secondary/informational, is "
        "not a GO criterion in either run, and is not interpreted as one.", "",
        "#### Activation and mechanism delta (recheck raw records)", "",
        "| job | arm | records with applicable=true | advice attempts total | realloc-move advice attempts total | distinct `thp_advised_bytes_delta` values |",
        "|---|---|---:|---:|---:|---|",
    ]
    for job in jobs:
        for arm in job["arms"]:
            row = job["activation"][arm]
            attempts = "null" if row["attempt_total"] is None else str(row["attempt_total"])
            move = "n/a" if row["move_attempts_total"] is None else str(row["move_attempts_total"])
            advised = ", ".join(str(value) for value in row["advised_bytes_values"]) or "none"
            lines.append(f"| {job['kind']} / {job['scenario']} | {arm} | {row['applicable_records']} | "
                         f"{attempts} | {move} | {advised} |")
    lines += [
        "",
        "The `sefer_rmmin1` row above is that arm's own activation record and matches the imported "
        "validator's oracle: applicable=true with exactly one advice attempt on every x2 timing record "
        "(40 of 40) and applicable=false with zero attempts on every x1p25 record. The plain `sefer` arm "
        "reports `realloc_advice_attempts` as null and carries no `fresh_advice_telemetry` (shown as `n/a`), "
        "and `mi` carries no Sefer counters, so no between-arm attempt-count difference is computed for "
        "either; null does not mean zero attempts. The guard jobs have no advice-activation oracle: the "
        "table prints each arm's observed applicable-record count and attempt total there. The "
        "`thp_advised_bytes_delta` column is a separate observed byte delta carried by each record; it is "
        "not an attempt count and the CSV column `rmmin1_minus_sefer_thp_advised_bytes_delta` is the "
        "difference of those observed `thp_advised_bytes_delta` values only, not an attempt delta. That "
        "byte difference is an activation observation, not a time effect.",
        "",
        "#### Archive audit (recheck)", "",
        "| job | stored raw | stored files | status.txt bytes | smoke arms | reducer == p410_summary.md |",
        "|---|---|---:|---:|---|---|",
    ]
    for job in jobs:
        folder = job_dir(job["kind"], job["scenario"])
        count = sum(1 for row in archive_rows if row.startswith(folder.name + "/"))
        smoke_arms = len(read_smoke(folder, job["kind"]))
        lines.append(f"| {job['kind']} / {job['scenario']} | {job['raw_name']} | {count} | "
                     f"{(folder / 'status.txt').stat().st_size} | {smoke_arms} | yes |")
    lines += [
        "",
        "All eight jobs carry a `machine.txt` with the same slot HEAD and a per-job CPU string, a `bin.sha256` "
        "with a relative binary path, and a non-empty smoke file; every job also carries an empty `status.txt` "
        "(`0` bytes in the audit table). The CI step writes `status.txt` before the smoke phase and artifact "
        "upload also runs when a job fails, so the emptiness of `status.txt` and the presence of these "
        "artifacts demonstrate only that the archive was produced from the dispatched jobs: they are not "
        "evidence of the overall GitHub Actions job or run conclusion, and this digest infers none from them. "
        "Machine/dependency copies are redacted as described in the archive paragraph. The two dispatch kinds "
        "were separate jobs: the timing run holds only the three timing jobs and the guard run only the five "
        "guard jobs, which is the slot matrix.",
        "",
        "Verdicts are criterion flags only. The owner decision on enabling the lever or changing any default "
        "remains open.",
        "",
    ]
    return "\n".join(lines)


def write_csv(jobs, first, archive_ok):
    fields = ["row_type", "run_label", "kind", "scenario", "run_id", "source_commit", "base_commit",
              "cpu", "kernel", "reps", "numerator", "denominator", "metric", "geometric_mean",
              "ci_low", "ci_high", "owner_upper_le_1", "first_run_geometric_mean",
              "first_run_ci_low", "first_run_ci_high", "first_run_owner_upper_le_1", "arm",
              "median_peak_rss_mib", "rss_ratio_vs_sefer", "rss_delta_mib", "dual_rule_breach",
              "first_run_median_peak_rss_mib", "first_run_rss_ratio_vs_sefer",
              "first_run_rss_delta_mib", "first_run_dual_rule_breach",
              "rmmin1_attempt_total", "rmmin1_minus_sefer_thp_advised_bytes_delta", "archive_manifest_ok"]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()

    def emit(row_type, label, job, run, head, base, cpu, kernel, row):
        values = {"row_type": row_type, "run_label": label, "kind": job["kind"],
                  "scenario": job["scenario"], "run_id": run, "source_commit": head,
                  "base_commit": base, "cpu": cpu, "kernel": kernel, "reps": job["reps"],
                  "archive_manifest_ok": archive_ok if label == "recheck" else ""}
        values.update(row)
        writer.writerow(values)

    for label in ("first_run", "recheck"):
        for job in jobs:
            first_job = first[(job["kind"], job["scenario"])]
            if label == "first_run":
                run, head, cpu = first_job["run"], first_job["head"], first_job["cpu"]
                kernel = first_job["kernel"]
                comparisons, rss = first_job["comparisons"], first_job["rss"]
                attempts, mechanism = "", ""
            else:
                run = TIMING_RUN if job["kind"] == "timing" else GUARD_RUN
                head, cpu = SLOT_COMMIT, job["info"]["cpu"]
                kernel = job["info"]["kernel"] or "not recorded"
                comparisons, rss = job["comparisons"], job["rss"]
                attempts, mechanism = mechanism_delta(job)
                attempts = "" if attempts is None else attempts
            primary = "realloc_wall_ns_per_op" if job["kind"] == "timing" else "root_ns_per_op"
            for num, den, name in sorted(comparisons):
                table = dict(comparisons[(num, den, name)])
                row = {"numerator": num, "denominator": den, "metric": name,
                       "geometric_mean": fmt(table["point"]), "ci_low": fmt(table["low"]),
                       "ci_high": fmt(table["high"]),
                       "owner_upper_le_1": yes_no(table.get("crit", "")),
                       "rmmin1_attempt_total": attempts,
                       "rmmin1_minus_sefer_thp_advised_bytes_delta": mechanism}
                if label == "recheck":
                    row["owner_upper_le_1"] = (
                        criterion_flag(job, (num, den))
                        if name == primary and is_owner_criterion(job, (num, den)) else "")
                    first_table = first_job["comparisons"].get((num, den, name))
                    if first_table is not None:
                        row.update({"first_run_geometric_mean": fmt(first_table["point"]),
                                    "first_run_ci_low": fmt(first_table["low"]),
                                    "first_run_ci_high": fmt(first_table["high"]),
                                    "first_run_owner_upper_le_1": yes_no(first_table["crit"])})
                emit("ratio", label, job, run, head,
                     BASE_COMMIT if label == "recheck" else first_job["base"],
                     cpu, kernel, row)
            for arm in sorted(rss):
                table = dict(rss[arm])
                row = {"arm": arm, "median_peak_rss_mib": fmt(table["median_mib"], 8),
                       "rss_ratio_vs_sefer": fmt(table["ratio"], 8),
                       "rss_delta_mib": fmt(table["delta_mib"], 8),
                       "dual_rule_breach": str(table["breach"]).lower(),
                       "rmmin1_attempt_total": attempts,
                       "rmmin1_minus_sefer_thp_advised_bytes_delta": mechanism}
                if label == "recheck":
                    first_table = first_job["rss"].get(arm)
                    if first_table is not None:
                        row.update({"first_run_median_peak_rss_mib": fmt(first_table["median_mib"], 8),
                                    "first_run_rss_ratio_vs_sefer": fmt(first_table["ratio"], 8),
                                    "first_run_rss_delta_mib": fmt(first_table["delta_mib"], 8),
                                    "first_run_dual_rule_breach": str(first_table["breach"]).lower()})
                emit("rss", label, job, run, head,
                     BASE_COMMIT if label == "recheck" else first_job["base"],
                     cpu, kernel, row)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------

def build():
    validator = load_module("p410_slot_validator", "p410_slot_validator.py")
    reducer = load_module("p410_slot_reducer", "p410_slot_reducer.py")
    archive_rows = verify_archive()
    jobs = [collect_job(validator, reducer, kind, scenario) for kind, scenario in JOBS]
    first = read_first_run()
    block = generated_block(jobs, first, archive_rows)
    text = write_csv(jobs, first, "true")
    require_no_workspace_paths(block.encode("utf-8"), "generated report block")
    require_no_workspace_paths(text.encode("utf-8"), "generated CSV")
    return jobs, first, block, text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", dest="print_only", action="store_true",
                        help="print the generated block and CSV to stdout; write nothing")
    parser.add_argument("--check-report", type=Path,
                        help="compare the report's generated block (and the CSV) byte-exactly")
    parser.add_argument("--selftest", action="store_true", help="synthetic fixture selftest; no measurement")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    jobs, first, block, csv_text = build()
    if args.print_only:
        print(block, end="")
        print("\n[CSV]\n" + csv_text, end="")
        return 0
    block_bytes = block.encode("utf-8")
    csv_bytes = csv_text.encode("utf-8")
    if args.check_report:
        report_bytes = read_lf_bytes(args.check_report, str(args.check_report))
        check_report_bytes(report_bytes, block_bytes)
        print(f"[check-report] OK: report is LF-only and the generated block is byte-identical "
              f"in {args.check_report}")
        require(CSV_PATH.is_file(), "companion CSV absent")
        require(read_lf_bytes(CSV_PATH, CSV_PATH.name) == csv_bytes,
                "companion CSV bytes differ from fresh digest")
        print(f"[check-report] OK: companion CSV is LF-only and byte-identical ({CSV_PATH.name})")
        return 0
    report_bytes = read_lf_bytes(REPORT, str(REPORT.relative_to(ROOT)))
    updated = replace_block(report_bytes, block_bytes)
    if updated != report_bytes:
        REPORT.write_bytes(updated)
        print(f"[write] {REPORT.relative_to(ROOT)}")
    else:
        print(f"[unchanged] {REPORT.relative_to(ROOT)}")
    if not CSV_PATH.is_file() or read_lf_bytes(CSV_PATH, CSV_PATH.name) != csv_bytes:
        CSV_PATH.write_bytes(csv_bytes)
        print(f"[write] {CSV_PATH.relative_to(ROOT)}")
    else:
        print(f"[unchanged] {CSV_PATH.relative_to(ROOT)}")
    for job in jobs:
        print(f"[verified] {job['dir']}: validator ok, reducer summary byte-identical, "
              f"manifest ok, host {job['info']['cpu']}")
    return 0


# ---------------------------------------------------------------------------
# Selftest (synthetic fixture only; measures nothing)
# ---------------------------------------------------------------------------

def _synthetic_timing(scenario):
    records = []
    for rep in range(1, 41):
        for arm in TIMING_ARMS:
            big = scenario in ("realloc_x2_cold", "realloc_x2_warm")
            counters = {
                "realloc_calls": 16 if big else 32,
                "realloc_inplace": 3 if big else 0,
                "realloc_move_dest_small": 11 if big else 32,
                "realloc_move_dest_large_realloc_move": 2 if big else 0,
                "realloc_move_dest_large_alloc": 0,
                "realloc_move_bytes": 2359232 if big else 384352,
                "realloc_move_origin_realloc_move": 13 if big else 32,
                "realloc_move_origin_alloc": 0,
                "realloc_advice_attempts": None,
                "realloc_advice_applicable": False,
                "realloc_wall_ns": 1000.0 + rep,
                "realloc_counter_scope": "process_wide_delta_window_timer_start_to_stop",
                "realloc_instrumentation": "bench_internals_on_times_include_overhead",
            }
            if arm in ("sefer_rmmin1", "sefer_rm1") and big:
                counters["realloc_advice_attempts"] = 1
                counters["realloc_advice_applicable"] = True
            if arm in ("sefer_rmmin1", "sefer_rm1") and not big:
                counters["realloc_advice_attempts"] = 0
            if arm == "mi":
                for key in list(counters):
                    if key not in ("realloc_wall_ns", "realloc_advice_applicable",
                                   "realloc_counter_scope", "realloc_instrumentation"):
                        counters[key] = None
            scale = {"sefer": 2.0, "sefer_rmmin1": 1.0, "sefer_rm1": 1.1, "mi": 1.5}[arm]
            records.append({"rep": rep, "scenario": scenario, "arm": arm, "ops": 18,
                            "ns_per_op": 100.0 * scale + rep, "peak_rss": 1 << 20,
                            "realloc_counters": counters})
    return records


def _synthetic_guard(scenario):
    records = []
    for rep in range(1, 11):
        for arm in GUARD_ARMS:
            counters = {key: 0 for key in (
                "realloc_calls", "realloc_inplace", "realloc_move_dest_small",
                "realloc_move_dest_large_realloc_move", "realloc_move_dest_large_alloc",
                "realloc_move_bytes", "realloc_move_origin_realloc_move", "realloc_move_origin_alloc")}
            counters.update({"realloc_advice_attempts": None, "realloc_advice_applicable": False,
                             "realloc_wall_ns": 10.0, "realloc_counter_scope": "scope",
                             "realloc_instrumentation": "bench-internals"})
            if arm == "sefer_rmmin1":
                counters["realloc_advice_attempts"] = 0
                counters["realloc_advice_applicable"] = True
            if arm == "mi":
                for key in list(counters):
                    if key not in ("realloc_wall_ns", "realloc_advice_applicable",
                                   "realloc_counter_scope", "realloc_instrumentation"):
                        counters[key] = None
            scale = {"sefer": 2.0, "sefer_rmmin1": 1.01, "mi": 1.5}[arm]
            records.append({"rep": rep, "scenario": scenario, "arm": arm, "ops": 1000,
                            "ns_per_op": 10.0 * scale + rep * 0.001, "peak_rss": 1 << 20,
                            "realloc_counters": counters})
    return records


def _write_records(path, records):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")


def selftest():
    validator = load_module("p410_slot_validator", "p410_slot_validator.py")
    reducer = load_module("p410_slot_reducer", "p410_slot_reducer.py")
    failures = []

    def check(name, fn):
        try:
            fn()
        except SystemExit as exc:
            failures.append(f"{name}: {exc}")
        except Exception as exc:  # noqa: BLE001 - selftest reports any failure
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
        else:
            print(f"[selftest] ok: {name}")

    def fixture_job(kind, scenario):
        reps = 40 if kind == "timing" else 10
        records = _synthetic_timing(scenario) if kind == "timing" else _synthetic_guard(scenario)
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            raw = Path(temp) / "raw.jsonl"
            _write_records(raw, records)
            check_validate = lambda: validator.validate(str(raw), scenario, kind, reps)
            check_validate()
            summary_bytes, ratios, rss = reduce_job(validator, reducer, kind, scenario, raw, temp)
            require(len(ratios) >= 1 and len(rss) == len(records) // reps,
                    "reducer fixture output shape")
            primary = "realloc_wall_ns_per_op" if kind == "timing" else "root_ns_per_op"
            by = {(r["rep"], r["arm"]): r for r in records}
            tcrit = reducer.TCRIT_DF39 if reps == 40 else reducer.TCRIT_DF9
            for pair in (("sefer_rmmin1", "sefer"),):
                point, low, high = ratio_ci(by, pair[0], pair[1], primary, reps, tcrit)
                printed = ratios[f"{pair[0]}/{pair[1]}"]
                require((fmt(point), fmt(low), fmt(high))
                        == (fmt(printed["point"]), fmt(printed["low"]), fmt(printed["high"])),
                        "fixture reducer/independent agreement")
            require(summary_bytes.startswith(b"# P410 job summary"), "fixture summary header")

    check("timing fixture validates and reduces", lambda: fixture_job("timing", "realloc_x2_warm"))
    check("timing x1p25 fixture validates and reduces", lambda: fixture_job("timing", "realloc_x1p25"))
    check("guard fixture validates and reduces", lambda: fixture_job("guard", "large"))

    def bad_fixture_rejected():
        records = _synthetic_timing("realloc_x2_warm")
        records[0]["realloc_counters"]["realloc_calls"] = 99
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            raw = Path(temp) / "raw.jsonl"
            _write_records(raw, records)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    validator.validate(str(raw), "realloc_x2_warm", "timing", 40)
            except SystemExit:
                return
        fail("validator accepted a corrupted counter fixture")

    check("validator fails closed on a corrupted fixture", bad_fixture_rejected)

    def manifest_checks():
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            root = Path(temp)
            (root / "job").mkdir()
            payload = b'{"a":1}\n'
            (root / "job" / "raw.jsonl").write_bytes(payload)
            good = f"sha256={sha256(payload)} bytes={len(payload)} path=job/raw.jsonl\n"
            parsed, comments = parse_manifest("# origin\n" + good)
            require(len(parsed) == 1 and comments == ["# origin"], "manifest parse")
            require(parsed["job/raw.jsonl"]["bytes"] == str(len(payload)), "manifest bytes")
            try:
                parse_manifest(good.replace("bytes=", "size="))
            except SystemExit:
                pass
            else:
                fail("manifest accepted a row without bytes")
            gz = gzip.compress(payload * 5000, compresslevel=9, mtime=0)
            require(gzip.compress(payload * 5000, compresslevel=9, mtime=0) == gz,
                    "gzip reproducibility")
            require(gzip.decompress(gz) == payload * 5000, "gzip decode round-trip")

    check("manifest parsing and gzip reproducibility", manifest_checks)

    def build_archive_fixture(root):
        """Write a complete, valid synthetic archive tree plus its manifest."""
        root.mkdir(parents=True)
        manifest_lines = [
            f"# slot commit {SLOT_COMMIT}",
            f"# base commit {BASE_COMMIT}",
            f"# branch {BRANCH}",
            f"# timing run {TIMING_RUN}",
            f"# guard run {GUARD_RUN}",
        ]
        for kind, scenario in JOBS:
            run = TIMING_RUN if kind == "timing" else GUARD_RUN
            folder = root / f"{kind}-{scenario}-{run}"
            folder.mkdir()
            machine = (
                f"kind: {kind}\n"
                f"scenario: {scenario}\n"
                f"git HEAD: {SLOT_COMMIT}\n"
                "rustc: rustc 1.0.0-fixture\n"
                + ("kernel: Linux 6.0.0-fixture x86_64 GNU/Linux\n" if kind == "timing" else "")
                + f"cpu: {EXPECTED_CPU[(kind, scenario)]}\n"
                f"Cargo.lock SHA-256: {CARGO_LOCK_SHA256}  Cargo.lock\n"
                "THP enabled: madvise\n"
            )
            files = {
                "machine.txt": machine.encode("utf-8"),
                "bin.sha256": ("0" * 64 + "  target/release/bin/" +
                               ("judge" if kind == "timing" else "vj") + "\n").encode("utf-8"),
                "status.txt": b"",
                "p410_summary.md": b"# P410 job summary\n\nfixture\n",
            }
            if kind == "timing":
                files["smoke.jsonl"] = (b'{"arm":"sefer"}\n{"arm":"sefer_rmmin1"}\n'
                                        b'{"arm":"sefer_rm1"}\n{"arm":"mi"}\n')
                payload = b'{"a":1}\n' * 30000  # > 200 KiB, so gzip is policy-required
                files["raw.jsonl.gz"] = gzip.compress(payload, compresslevel=9, mtime=0)
            else:
                files["smoke.txt"] = b'{"arm":"sefer"}\n{"arm":"sefer_rmmin1"}\n{"arm":"mi"}\n'
                files["libmimalloc-sys.txt"] = b"libmimalloc-sys v0.1.49\nmimalloc v0.1.52\n"
                files["raw.jsonl"] = b'{"a":1}\n' * 1000  # <= 200 KiB uncompressed raw
            for name, data in files.items():
                (folder / name).write_bytes(data)
                entry = f"sha256={sha256(data)} bytes={len(data)} path={folder.name}/{name}"
                if name.endswith(".gz"):
                    decoded = gzip.decompress(data)
                    entry += f" decoded_sha256={sha256(decoded)} decoded_bytes={len(decoded)}"
                manifest_lines.append(entry)
        (root / "manifest.sha256").write_bytes(
            ("\n".join(manifest_lines) + "\n").encode("utf-8"))

    def archive_verify_fixture():
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            root = Path(temp) / "recheck"
            build_archive_fixture(root)
            saved = (globals()["ARCHIVE"], globals()["MANIFEST"])
            try:
                globals()["ARCHIVE"] = root
                globals()["MANIFEST"] = root / "manifest.sha256"
                rows = verify_archive()
                require(len(rows) == sum(len(expected_files(kind)) + 1 for kind, _ in JOBS),
                        "fixture manifest row count")
                timing = root / f"timing-realloc_x2_warm-{TIMING_RUN}"

                def expect_reject(label):
                    try:
                        verify_archive()
                    except SystemExit:
                        return
                    fail(label)

                def expect_reject_with(fragment, label):
                    try:
                        verify_archive()
                    except SystemExit as exc:
                        require(fragment in str(exc),
                                f"{label}: rejection message {str(exc)!r} lacks {fragment!r}")
                        return
                    fail(label)

                (timing / "raw.jsonl").write_bytes(b'{"a":1}\n')
                expect_reject("verify_archive accepted a raw.jsonl sibling beside selected raw.jsonl.gz")
                (timing / "raw.jsonl").unlink()
                guard = root / f"guard-large-{GUARD_RUN}"
                (guard / "raw.jsonl.gz").write_bytes(
                    gzip.compress(b'{"a":1}\n' * 30000, compresslevel=9, mtime=0))
                expect_reject("verify_archive accepted a raw.jsonl.gz sibling beside selected raw.jsonl")
                (guard / "raw.jsonl.gz").unlink()
                (timing / "extra.txt").write_bytes(b"x")
                expect_reject("verify_archive accepted an unmanifested job-directory file")
                (timing / "extra.txt").unlink()
                (root / "extra-root.txt").write_bytes(b"x")
                expect_reject("verify_archive accepted an unmanifested archive-root entry")
                (root / "extra-root.txt").unlink()
                original = (timing / "p410_summary.md").read_bytes()
                (timing / "p410_summary.md").write_bytes(original + b"tamper\n")
                expect_reject("verify_archive accepted a size change without a manifest update")
                (timing / "p410_summary.md").write_bytes(original)
                # Same length, one flipped bit: only the SHA-256 comparison can
                # reject this. Dropping that comparison turns this check red.
                flipped = bytearray(original)
                flipped[0] ^= 0x01
                require(len(flipped) == len(original), "flip fixture changed the byte length")
                (timing / "p410_summary.md").write_bytes(bytes(flipped))
                expect_reject_with(
                    "SHA-256 mismatch",
                    "verify_archive accepted a same-length single-byte change without a manifest update")
                (timing / "p410_summary.md").write_bytes(original)
                verify_archive()
            finally:
                globals()["ARCHIVE"], globals()["MANIFEST"] = saved

    check("verify_archive accepts a valid fixture and rejects tampering", archive_verify_fixture)

    def block_roundtrip():
        begin, end = BEGIN.encode("utf-8"), END.encode("utf-8")
        sample = b"intro\n" + begin + b"\n" + b"old\n" + end + b"\ntail\n"
        replaced = replace_block(sample, b"new")
        require(replaced == b"intro\n" + begin + b"\nnew\n" + end + b"\ntail\n",
                "byte block replacement")
        try:
            replace_block(b"no markers", b"new")
        except SystemExit:
            pass
        else:
            fail("block replacement accepted a report without markers")

    check("generated block replacement (bytes)", block_roundtrip)

    def strict_byte_checks():
        begin, end = BEGIN.encode("utf-8"), END.encode("utf-8")
        block = b"generated line one\ngenerated line two"
        good = b"intro\n" + begin + b"\n" + block + b"\n" + end + b"\ntail\n"
        check_report_bytes(good, block)
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            path = Path(temp) / "report.md"
            # A CRLF --check-report fixture must be rejected (read_lf_bytes +
            # strict block comparison), not newline-normalized into a pass.
            path.write_bytes(good.replace(b"\n", b"\r\n"))
            try:
                check_report_bytes(read_lf_bytes(path, path.name), block)
            except SystemExit:
                pass
            else:
                fail("strict check-report accepted a CRLF report fixture")
            # A CR outside the generated block must be rejected as well.
            path.write_bytes(good.replace(b"tail\n", b"tail\r\n"))
            try:
                check_report_bytes(read_lf_bytes(path, path.name), block)
            except SystemExit:
                pass
            else:
                fail("strict check-report accepted a CR outside the generated block")
            # A differing block byte must be rejected.
            path.write_bytes(good.replace(b"two", b"TWO"))
            try:
                check_report_bytes(read_lf_bytes(path, path.name), block)
            except SystemExit:
                pass
            else:
                fail("strict check-report accepted a differing block byte")
            # The exact LF fixture passes.
            path.write_bytes(good)
            check_report_bytes(read_lf_bytes(path, path.name), block)
            # Strict summary bytes reject CRLF too.
            summary = Path(temp) / "p410_summary.md"
            summary.write_bytes(b"# P410 job summary\r\nfixture\r\n")
            try:
                read_lf_bytes(summary, "reduced p410_summary.md")
            except SystemExit:
                pass
            else:
                fail("strict summary bytes accepted a CRLF fixture")
            summary.write_bytes(b"# P410 job summary\nfixture\n")
            require(read_lf_bytes(summary, "reduced p410_summary.md")
                    == b"# P410 job summary\nfixture\n", "strict summary bytes round-trip")

    check("strict LF-only report and summary byte checks (incl. CRLF rejection)", strict_byte_checks)

    def oracle_rejections():
        records = _synthetic_timing("realloc_x2_warm")
        for record in records:
            if record["arm"] == "sefer_rmmin1":
                record["realloc_counters"]["realloc_advice_attempts"] = 2
        with tempfile.TemporaryDirectory(prefix="p410-selftest-") as temp:
            raw = Path(temp) / "raw.jsonl"
            _write_records(raw, records)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    validator.validate(str(raw), "realloc_x2_warm", "timing", 40)
            except SystemExit:
                return
        fail("validator accepted a wrong advice-attempt fixture")

    check("validator fails closed on a wrong oracle", oracle_rejections)

    def workspace_path_guard():
        posix_fixture = b"(" + b"/" + b"home" + b"/" + b"runner" + b"/" + b"work" + b"/x" + b"/x" + b")"
        drive_fixture = b"path=" + b"C" + b":" + b"\\" + b"tmp" + b"\\" + b"x"
        redacted_fixture = (b"sefer-alloc v0.3.0 (" + b"<ci-workspace>" + b"/sefer-alloc)\n")
        require(find_workspace_paths(posix_fixture), "posix fixture not detected")
        require(find_workspace_paths(drive_fixture), "drive fixture not detected")
        require(not find_workspace_paths(redacted_fixture), "redaction marker falsely detected")
        try:
            require_no_workspace_paths(posix_fixture, "generated fixture")
        except SystemExit:
            pass
        else:
            fail("path guard accepted a workspace path in generated output")
        require_no_workspace_paths(redacted_fixture, "clean archive fixture")
        require_no_workspace_paths(b"### clean generated block\n", "clean generated block fixture")

    check("workspace path guard (archive and generated output)", workspace_path_guard)

    if failures:
        for failure in failures:
            print(f"[selftest] FAIL: {failure}")
        return 1
    print(f"[selftest] PASS: synthetic fixtures only; no measurement, no repository writes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
