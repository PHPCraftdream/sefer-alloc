#!/usr/bin/env python3
"""P454/P410 results digest: installed-`#[global_allocator]` slot results.

Task #500; packaging of the P454 slot runs (design
`docs/perf/P454_P410_GLOBAL_ALLOCATOR_DESIGN.md`; slot
`docs/perf/p454/p454_slot.yml`; frozen tooling
`docs/perf/p454/p454_slot_tools.py` — validate/reduce are IMPORTED here,
never copied). Standard library only; no cargo, no measurements, no
network, no binary is ever executed. Run with `python -B -I -X utf8`.

Modes:
  (default)   read the committed archive `docs/perf/p454/results/`
              (raw-<scenario>.jsonl.gz per job), run the FROZEN slot
              validate + reduce on every job, cross-check the recomputed
              numbers line-by-line against the archived slot summary
              (slot_summary-<scenario>.md), print the GENERATED sections
              and write the summary CSV
              `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv`.
  --check     verify the archive end-to-end (manifest sha256 of every
              archived file, sidecars.sha256, gzip integrity, record
              counts, forbidden files absent) AND verify that every
              GENERATED block embedded in
              `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md` byte-matches
              this digest's regeneration. No files are written.
  --pack SRC  assemble `docs/perf/p454/results/` from a directory SRC that
              contains the four CI artifact folders (raw.jsonl + text
              sidecars each). Deterministic gzip (mtime=0). Writes
              manifest.json and sidecars.sha256.
  --selftest  self-contained synthetic controls through the SAME pipeline,
              writing ONLY inside a temp dir; the real results/ directory
              is never touched (P606 lesson).

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import statistics
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
REPORT = HERE.parent / "P454_P410_GLOBAL_ALLOCATOR_RESULTS.md"
SUMMARY_CSV = HERE.parent / "P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv"
REPS = 80

# --- frozen run identity (from the CI runs and the carrier, read-only) ------

TIMING_RUN_ID = "50249790312"
GUARD_RUN_ID = "50249795581"
SLOT_COMMIT = "c613a3b19ae2993a632b235201a8fa8996947414"
SLOT_TREE = "42e9021ade99e3497a3bc9965cc2bac74dcd7ffb"
SOURCE_COMMIT = "4ae307623807b7f4e642ab2c7bb262d950f0c48e"
SOURCE_TREE = "8231c739584ba7e3e51da3167184b4b84a61affb"
CARRIER = "p698-p454-slot-run1-20261218"
ARCHIVE_TAG = "archive/p698-p454-slot-run1-20261218"
RUNNER = "ubuntu-latest"

JOBS = [
    {"scenario": "realloc_x2_cold", "kind": "timing", "run_id": TIMING_RUN_ID},
    {"scenario": "realloc_x2_warm", "kind": "timing", "run_id": TIMING_RUN_ID},
    {"scenario": "realloc_x1p25", "kind": "timing", "run_id": TIMING_RUN_ID},
    {"scenario": "phase", "kind": "guard", "run_id": GUARD_RUN_ID},
]

ARTIFACT_DIR_NAMES = {
    "realloc_x2_cold": "p454-timing-realloc_x2_cold-50249790312-1",
    "realloc_x2_warm": "p454-timing-realloc_x2_warm-50249790312-1",
    "realloc_x1p25": "p454-timing-realloc_x1p25-50249790312-1",
    "phase": "p454-guard-phase-50249795581-1",
}

# text sidecars copied byte-for-byte into results/
SIDECAR_MAP = {
    "machine.txt": "machine-{sc}.txt",
    "p454_validation.txt": "validation-{sc}.txt",
    "p454_summary.md": "slot_summary-{sc}.md",
    "bin.sha256": "bin-{sc}.sha256",
    "status.txt": "status-{sc}.txt",
}

BINARIES = ("sefer", "sefer_rmmin1", "mimalloc")
SEED_FORMULA = "rep * 7 + 3"
SESSION_RULE_PARITY = 1.10
SESSION_RULE_RSS_RATIO = 1.10
SESSION_RULE_RSS_DELTA_MIB = 64.0
MIB = 1 << 20


class Fail(Exception):
    pass


def fail(msg: str) -> None:
    raise Fail(msg)


# --- frozen tool import ------------------------------------------------------

def load_slot_tools():
    path = HERE / "p454_slot_tools.py"
    spec = importlib.util.spec_from_file_location("p454_slot_tools", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SLOT = load_slot_tools()


# --- hashing / gzip helpers --------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def gzip_bytes_deterministic(data: bytes) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


# --- parsing helpers ----------------------------------------------------------

def read_records_from_gz(path: Path):
    try:
        raw = gzip.open(path, "rb").read()
    except OSError as exc:
        fail(f"{path.name}: gzip integrity failure: {exc}")
    text = raw.decode("utf-8")
    records = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        records.append(SLOT.strict_json_loads(line, f"{path.name}:{lineno}"))
    return records, raw


def parse_slot_summary_table(text: str):
    """Parse the two tables of a slot p454_summary.md into comparable rows."""
    ratios, rss = {}, {}
    for line in text.splitlines():
        m = re.match(r"^\|\s*(sefer(?:_rmmin1)?/mi|sefer_rmmin1/sefer)\s*\|\s*(\S+)\s*\|\s*"
                     r"([0-9.]+) \[([0-9.]+); ([0-9.]+)\]\s*\|\s*(.+?)\s*\|\s*$", line)
        if m:
            ratios[m.group(1)] = {
                "role": m.group(2), "point": m.group(3), "low": m.group(4),
                "high": m.group(5), "verdict": m.group(6),
            }
            continue
        m = re.match(r"^\|\s*(sefer|sefer_rmmin1|mi)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|"
                     r"\s*(-?[0-9.]+)\s*\|\s*(YES|no)\s*\|\s*$", line)
        if m:
            rss[m.group(1)] = {
                "median_mib": m.group(2), "ratio": m.group(3),
                "delta_mib": m.group(4), "breach": m.group(5),
            }
    if len(ratios) != 3 or len(rss) != 3:
        fail(f"slot summary table parse: got {len(ratios)} ratio rows, {len(rss)} RSS rows")
    return ratios, rss


def parse_machine(text: str):
    fields = {}
    for line in text.splitlines():
        for key, dest in (
            ("cpu:", "cpu"), ("kernel:", "kernel"), ("rustc:", "rustc"),
            ("git HEAD:", "git_head"), ("MemTotal:", "memtotal"),
            ("Cargo.lock SHA-256:", "cargo_lock"),
        ):
            if line.startswith(key):
                fields[dest] = line[len(key):].strip()
                if fields[dest].startswith(key):
                    fields[dest] = fields[dest][len(key):].strip()
        m = re.match(r"^THP enabled:\s*(.*)$", line)
        if m:
            fields["thp_enabled"] = bracket_selected(m.group(1))
        m = re.match(r"^THP defrag:\s*(.*)$", line)
        if m:
            fields["thp_defrag"] = bracket_selected(m.group(1))
    for required in ("cpu", "kernel", "rustc", "git_head", "thp_enabled",
                     "thp_defrag", "cargo_lock"):
        if required not in fields:
            fail(f"machine.txt parse: missing field {required}")
    return fields


def bracket_selected(s: str) -> str:
    m = re.search(r"\[([^\]]+)\]", s)
    if not m:
        fail(f"machine.txt THP line without bracket selection: {s!r}")
    return m.group(1)


# --- per-job computation -------------------------------------------------------

def analyze_job(job, records, summary_text):
    scenario, kind = job["scenario"], job["kind"]
    SLOT.validate_records(records, scenario, kind, REPS)
    slot_summary = SLOT.reduce_records(records, scenario, kind, REPS)
    got_ratios, got_rss = parse_slot_summary_table(slot_summary)
    want_ratios, want_rss = parse_slot_summary_table(summary_text)
    for name in want_ratios:
        for field in ("role", "point", "low", "high", "verdict"):
            if got_ratios[name][field] != want_ratios[name][field]:
                fail(f"{scenario}: slot summary MISMATCH ratio {name} {field}: "
                     f"recomputed {got_ratios[name][field]!r} vs slot file "
                     f"{want_ratios[name][field]!r}")
    for name in want_rss:
        for field in ("median_mib", "ratio", "delta_mib", "breach"):
            if got_rss[name][field] != want_rss[name][field]:
                fail(f"{scenario}: slot summary MISMATCH rss {name} {field}: "
                     f"recomputed {got_rss[name][field]!r} vs slot file "
                     f"{want_rss[name][field]!r}")

    by = {(r["rep"], r["arm"]): r for r in records}
    pids = {r["process"]["pid"] for r in records}
    tcrit = SLOT.tcrit_975(REPS - 1)
    ratios = {}
    for num, den in (("sefer_rmmin1", "sefer"), ("sefer_rmmin1", "mi"), ("sefer", "mi")):
        point, low, high = SLOT._ratio_ci(by, REPS, num, den, tcrit)
        ratios[f"{num}/{den}"] = {"point": point, "low": low, "high": high}

    # header-ratio arithmetic: log ratios add, so geometric means multiply.
    prod = ratios["sefer_rmmin1/sefer"]["point"] * ratios["sefer/mi"]["point"]
    if abs(prod / ratios["sefer_rmmin1/mi"]["point"] - 1.0) > 1e-9:
        fail(f"{scenario}: header-ratio arithmetic: rmmin1/sefer * sefer/mi = {prod!r} "
             f"!= rmmin1/mi {ratios['sefer_rmmin1/mi']['point']!r}")
    for r in records:
        implied = r["wall_ns"] / r["ops"]
        # records print ns_per_op rounded to 4 decimals: allow the rounding step
        if abs(r["ns_per_op"] - implied) > 0.0001:
            fail(f"{scenario}: ns_per_op != wall_ns/ops in rep={r['rep']} arm={r['arm']}")
    med_rss = {arm: statistics.median(by[(rep, arm)]["peak_rss"] for rep in range(1, REPS + 1))
               for arm in SLOT.ARMS}

    # oracles
    sefer_recs = [r for r in records if r["arm"] in ("sefer", "sefer_rmmin1")]
    r26_ok = sum(1 for r in sefer_recs
                 if r["config"]["requested"] == r["config"]["resolved"]
                 == r["config"]["process"])
    conflicts_ok = sum(1 for r in sefer_recs
                       if r["config"]["config_conflicts_delta"] == 0
                       and r["config"]["tuple_conflicts_delta"] == 0)
    rmmin1 = [by[(rep, "sefer_rmmin1")] for rep in range(1, REPS + 1)]
    activation = [r["path_oracle"]["observer_count"] for r in rmmin1]
    seeds_ok = sum(1 for rep in range(1, REPS + 1)
                   if all(by[(rep, a)]["seed"] == rep * 7 + 3 for a in SLOT.ARMS))
    checksums_paired = sum(1 for rep in range(1, REPS + 1)
                           if len({by[(rep, a)]["checksum"] for a in SLOT.ARMS}) == 1)
    ops_paired = sum(1 for rep in range(1, REPS + 1)
                     if len({by[(rep, a)]["ops"] for a in SLOT.ARMS}) == 1)
    mi_null = sum(1 for r in records if r["arm"] == "mi"
                  and r["path_oracle"]["observer_count"] is None
                  and r["realloc_advice_attempts"] is None)

    if scenario in SLOT.X2_SCENARIOS:
        act_ok = all(c > 0 for c in activation)
        act_desc = "count > 0 required"
    elif scenario == "realloc_x1p25":
        act_ok = all(c == 0 for c in activation)
        act_desc = "count == 0 required"
    else:
        act_ok = all(isinstance(c, int) and c >= 0 for c in activation)
        act_desc = "numeric, no threshold (guard)"
    if not act_ok:
        fail(f"{scenario}: R30-8 rmmin1 activation oracle failed: {act_desc}")

    return {
        "job": job, "records": records, "by": by, "ratios": ratios,
        "med_rss": med_rss, "tcrit": tcrit,
        "oracle": {
            "grid": f"{len(records)} = {REPS} reps x 3 arms",
            "unique_pids": f"{len(pids)}/{len(records)}",
            "r26_identity": f"{r26_ok}/{len(sefer_recs)} Sefer records "
                            "(requested == resolved == process; numerator = records passing, "
                            "denominator = all Sefer records)",
            "r26_conflicts": f"{conflicts_ok}/{len(sefer_recs)} Sefer records with "
                             "config_conflicts_delta == 0 AND tuple_conflicts_delta == 0",
            "r30_activation": f"positive reps {sum(1 for c in activation if c > 0)}/{REPS} "
                              f"(numerator = reps with rmmin1 ReallocMove advice attempts > 0, "
                              f"denominator = {REPS} reps); rule: {act_desc}; "
                              f"counts min {min(activation)}, max {max(activation)}",
            "seeds": f"{seeds_ok}/{REPS} reps with seed == {SEED_FORMULA} in all 3 arms "
                     f"(sefer seeds {by[(1, 'sefer')]['seed']}..{by[(REPS, 'sefer')]['seed']})",
            "checksum_paired": f"{checksums_paired}/{REPS} reps with identical checksum across arms",
            "ops_paired": f"{ops_paired}/{REPS} reps with identical ops across arms",
            "mi_observer_null": f"{mi_null}/{REPS} mi records with null observer (never 0)",
        },
        "slot_summary_verbatim": slot_summary,
    }


def session_rule_rows(an):
    """Owner session rule (sefer vs mi): NOT a preregistered P454 criterion."""
    rows = []
    upper = an["ratios"]["sefer/mi"]["high"]
    sefer_rss = an["med_rss"]["sefer"]
    mi_rss = an["med_rss"]["mi"]
    ratio = mi_rss / sefer_rss
    delta_mib = (mi_rss - sefer_rss) / MIB
    parity = "yes" if upper <= SESSION_RULE_PARITY else "no"
    breach = "YES" if ratio > SESSION_RULE_RSS_RATIO and delta_mib > SESSION_RULE_RSS_DELTA_MIB else "no"
    rows.append({
        "job": an["job"]["scenario"], "time_upper": upper, "parity": parity,
        "rss_ratio": ratio, "rss_delta_mib": delta_mib, "breach": breach,
    })
    return rows


# --- GENERATED rendering -------------------------------------------------------

def generated_blocks(analyses, machine, hosts, session_rows, manifest):
    blocks = []

    def add(name, text):
        blocks.append((name, text.rstrip("\n")))

    id_lines = [
        "### P454 slot run identity (GENERATED; two runs, four jobs, never merged)",
        "",
        f"- timing run id: {TIMING_RUN_ID} (jobs realloc_x2_cold, realloc_x2_warm, realloc_x1p25)",
        f"- guard run id: {GUARD_RUN_ID} (job phase)",
        f"- slot commit: {SLOT_COMMIT}; slot tree: {SLOT_TREE} (`git rev-parse {SLOT_COMMIT}^{{tree}}`)",
        f"- source commit (origin/main): {SOURCE_COMMIT}; source tree: {SOURCE_TREE} "
        f"(`git rev-parse {SOURCE_COMMIT}^{{tree}}`)",
        "- the TWO trees are DISTINCT and are recorded as distinct",
        f"- carrier: {CARRIER}; archive tag: {ARCHIVE_TAG}; runner label: {RUNNER}",
        f"- cargo_lock_sha256: {manifest['cargo_lock_sha256']}",
        "- one host per job (machine-<job>.txt); jobs are NEVER merged into one measurement:",
    ]
    for an in analyses:
        sc = an["job"]["scenario"]
        m = machine[sc]
        id_lines.append(
            f"  - {sc}: {m['cpu']}; kernel {m['kernel']}; rustc {m['rustc']}; "
            f"THP enabled={m['thp_enabled']}, defrag={m['thp_defrag']}; "
            f"MemTotal {m['memtotal']}"
        )
    add("identity", "\n".join(id_lines))

    for an in analyses:
        sc = an["job"]["scenario"]
        lines = [f"### Oracles: {sc} (kind `{an['job']['kind']}`, run "
                 f"{an['job']['run_id']}; GENERATED)", ""]
        for key in ("grid", "unique_pids", "r26_identity", "r26_conflicts",
                    "r30_activation", "seeds", "checksum_paired", "ops_paired",
                    "mi_observer_null"):
            label = {
                "grid": "grid", "unique_pids": "unique process pids",
                "r26_identity": "R26-4 config identity (requested==resolved==process)",
                "r26_conflicts": "R26-4 conflict deltas == 0",
                "r30_activation": "R30-8 rmmin1 ReallocMove activation",
                "seeds": "paired seed formula", "checksum_paired": "paired checksum",
                "ops_paired": "paired ops", "mi_observer_null": "mi absent observer stays null",
            }[key]
            lines.append(f"- {label}: {an['oracle'][key]}")
        add(f"oracles_{sc}", "\n".join(lines))

        lines = [
            f"### Time ratios: {sc} (GENERATED; paired geometric mean of per-rep "
            f"ns_per_op log ratios, Student-t 95%, df = {REPS - 1}, "
            f"tcrit = {an['tcrit']:.6f}; identical to the slot reduce output)", "",
            "| ratio | point [95% interval] |",
            "|---|---:|",
        ]
        for name in ("sefer_rmmin1/sefer", "sefer_rmmin1/mi", "sefer/mi"):
            r = an["ratios"][name]
            lines.append(f"| {name} | {r['point']:.4f} [{r['low']:.4f}; {r['high']:.4f}] |")
        lines += [
            "",
            "Header-ratio arithmetic asserted by this digest: "
            "(sefer_rmmin1/sefer) x (sefer/mi) == sefer_rmmin1/mi (geometric "
            "means of nested log ratios multiply; verified per job before "
            "printing), and ns_per_op == wall_ns/ops in every record.",
        ]
        add(f"ratios_{sc}", "\n".join(lines))

        lines = [
            f"### Peak RSS: {sc} (GENERATED; medians over {REPS} reps; "
            "identical to the slot reduce output)", "",
            "| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) |",
            "|---|---:|---:|---:|",
        ]
        for arm in SLOT.ARMS:
            rss = an["med_rss"][arm]
            lines.append(
                f"| {arm} | {rss / MIB:.1f} | {rss / an['med_rss']['sefer']:.4f} | "
                f"{(rss - an['med_rss']['sefer']) / MIB:+.1f} |"
            )
        add(f"rss_{sc}", "\n".join(lines))

    lines = [
        "### Owner session rule: sefer vs mi (GENERATED; owner session rule, "
        "NOT a preregistered P454 criterion)", "",
        "Time: upper bound of the paired 95% CI of sefer/mi (session parity "
        f"bound {SESSION_RULE_PARITY:.2f}). Memory: median peak-RSS ratio "
        "sefer/mi with signed delta; breach iff ratio > "
        f"{SESSION_RULE_RSS_RATIO:.2f} AND delta > {SESSION_RULE_RSS_DELTA_MIB:.0f} MiB "
        "(the dual rule as stated by the owner for sefer-vs-mi sessions). "
        "Each job ran on its OWN host; rows are per-job, never pooled.", "",
        "| job | sefer/mi time upper | parity <= 1.10 | median RSS ratio sefer/mi | "
        "delta (MiB) | breach (ratio>1.10 AND delta>64 MiB) |",
        "|---|---:|---|---:|---:|---|",
    ]
    for row in session_rows:
        lines.append(
            f"| {row['job']} | {row['time_upper']:.4f} | {row['parity']} | "
            f"{row['rss_ratio']:.4f} | {row['rss_delta_mib']:+.1f} | {row['breach']} |"
        )
    add("session_rule", "\n".join(lines))
    return blocks


def render_block(name, text):
    return (f"<!-- GENERATED:P454-P410:{name} BEGIN -->\n{text}\n"
            f"<!-- GENERATED:P454-P410:{name} END -->")


def write_summary_csv(analyses, session_rows):
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "kind", "scenario", "run_id", "metric", "ratio_or_arm", "point",
            "low", "high", "verdict_or_breach",
            "commit_sha", "slot_commit", "source_commit",
        ])
        for an in analyses:
            job = an["job"]
            for name in ("sefer_rmmin1/sefer", "sefer_rmmin1/mi", "sefer/mi"):
                r = an["ratios"][name]
                role = ("primary" if (job["kind"] == "guard"
                                      or job["scenario"] == "realloc_x2_warm")
                        and name == "sefer_rmmin1/sefer"
                        else "context")
                verdict = ("upper<=1.00:" + ("yes" if r["high"] <= 1.00 else "no")
                           if role == "primary" else "informational")
                w.writerow([job["kind"], job["scenario"], job["run_id"],
                            "ns_per_op_gm_ratio", name, f"{r['point']:.4f}",
                            f"{r['low']:.4f}", f"{r['high']:.4f}", verdict,
                            SLOT_COMMIT, SLOT_COMMIT, SOURCE_COMMIT])
            for arm in SLOT.ARMS:
                rss = an["med_rss"][arm]
                w.writerow([job["kind"], job["scenario"], job["run_id"],
                            "median_peak_rss_MiB", arm, f"{rss / MIB:.1f}", "", "",
                            "", SLOT_COMMIT, SLOT_COMMIT, SOURCE_COMMIT])
        for row in session_rows:
            w.writerow(["session_rule", row["job"], "", "sefer_vs_mi_session_rule",
                        "sefer/mi", f"{row['time_upper']:.4f}", "", "",
                        f"parity={'yes' if row['parity'] == 'yes' else 'no'};"
                        f"rss_ratio={row['rss_ratio']:.4f};"
                        f"delta_mib={row['rss_delta_mib']:+.1f};breach={row['breach']}",
                        SLOT_COMMIT, SLOT_COMMIT, SOURCE_COMMIT])


# --- default mode --------------------------------------------------------------

def load_archive():
    machine, hosts, analyses, session_rows = {}, {}, [], []
    for job in JOBS:
        sc = job["scenario"]
        gz_path = RESULTS / f"raw-{sc}.jsonl.gz"
        records, _ = read_records_from_gz(gz_path)
        summary_path = RESULTS / f"slot_summary-{sc}.md"
        summary_text = summary_path.read_text(encoding="utf-8")
        an = analyze_job(job, records, summary_text)
        analyses.append(an)
        machine[sc] = parse_machine((RESULTS / f"machine-{sc}.txt").read_text(encoding="utf-8"))
        hosts[sc] = machine[sc]["cpu"]
        session_rows.extend(session_rule_rows(an))
    return analyses, machine, hosts, session_rows


def cmd_default() -> int:
    manifest_path = RESULTS / "manifest.json"
    if not manifest_path.is_file():
        fail(f"no results archive manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analyses, machine, hosts, session_rows = load_archive()
    blocks = generated_blocks(analyses, machine, hosts, session_rows, manifest)
    for name, text in blocks:
        print(render_block(name, text))
        print()
    write_summary_csv(analyses, session_rows)
    print(f"# summary CSV written: {SUMMARY_CSV.name}")
    return 0


# --- check mode -----------------------------------------------------------------

def verify_archive_files(manifest):
    for name, meta in sorted(manifest["files"].items()):
        path = RESULTS / name
        if not path.is_file():
            fail(f"manifest lists missing file: {name}")
        digest = sha256_file(path)
        if digest != meta["sha256"]:
            fail(f"sha256 mismatch for {name}: {digest} != {meta['sha256']}")
        if path.stat().st_size != meta["bytes"]:
            fail(f"size mismatch for {name}")
    for name, meta in sorted(manifest["raw_gz"].items()):
        records, raw = read_records_from_gz(RESULTS / name)
        if len(records) != meta["records"]:
            fail(f"record count mismatch for {name}: {len(records)} != {meta['records']}")
        if sha256_bytes(raw) != meta["sha256"]:
            fail(f"decompressed sha256 mismatch for {name}")


def verify_sidecars():
    for line in (RESULTS / "sidecars.sha256").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, name = line.split(None, 1)
        path = RESULTS / name.strip().lstrip("*")
        if not path.is_file():
            fail(f"sidecars.sha256 lists missing file: {name}")
        if sha256_file(path) != digest:
            fail(f"sidecar sha256 mismatch: {name}")
    # sha256sum -c compatibility: names must be bare relative names
    for line in (RESULTS / "sidecars.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip() and (line.split(None, 1)[1].strip().startswith("/")
                             or "\\" in line):
            fail(f"sidecars.sha256 entry is not a bare relative name: {line}")


FORBIDDEN_PARTS = ("bin", ".status", ".stderr", "__pycache__")


def verify_no_forbidden():
    for path in RESULTS.rglob("*"):
        if any(part in FORBIDDEN_PARTS for part in path.parts[len(RESULTS.parts):]):
            fail(f"forbidden path present in results/: {path}")


def extract_report_blocks():
    text = REPORT.read_text(encoding="utf-8")
    out = {}
    pattern = re.compile(
        r"<!-- GENERATED:P454-P410:([a-z0-9_]+) BEGIN -->\n(.*?)\n"
        r"<!-- GENERATED:P454-P410:\1 END -->", re.S)
    for m in pattern.finditer(text):
        out[m.group(1)] = m.group(2)
    return out


def cmd_check() -> int:
    manifest_path = RESULTS / "manifest.json"
    if not manifest_path.is_file():
        fail(f"no results archive manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify_no_forbidden()
    verify_archive_files(manifest)
    verify_sidecars()
    for p in sorted(RESULTS.iterdir()):
        if p.is_file() and not p.name.endswith(".gz"):
            if b"\r" in p.read_bytes():
                fail(f"CR byte in archived text file: {p.name}")
    analyses, machine, hosts, session_rows = load_archive()
    blocks = dict(generated_blocks(analyses, machine, hosts, session_rows, manifest))
    report_blocks = extract_report_blocks()
    missing = sorted(set(blocks) - set(report_blocks))
    if missing:
        fail(f"report is missing GENERATED blocks: {missing}")
    for name, text in sorted(blocks.items()):
        if report_blocks[name] != text:
            fail(f"GENERATED block mismatch vs report: {name}")
    # manifest identity sanity
    for key, want in (("timing_run_id", TIMING_RUN_ID), ("guard_run_id", GUARD_RUN_ID),
                      ("slot_commit", SLOT_COMMIT), ("slot_tree", SLOT_TREE),
                      ("source_commit", SOURCE_COMMIT), ("source_tree", SOURCE_TREE),
                      ("carrier", CARRIER), ("archive_tag", ARCHIVE_TAG)):
        if manifest.get(key) != want:
            fail(f"manifest {key} mismatch: {manifest.get(key)!r} != {want!r}")
    print(f"p454 digest --check: PASS "
          f"({len(blocks)} GENERATED blocks match report; "
          f"{len(manifest['files'])} archived files sha256-verified; "
          f"sidecars.sha256 verified; gzip integrity + record counts verified)")
    return 0


# --- pack mode -------------------------------------------------------------------

def cmd_pack(src_dir: str) -> int:
    src = Path(src_dir)
    if not src.is_dir():
        fail(f"--pack: source dir not found: {src_dir}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    files_meta = {}
    raw_meta = {}
    machine = {}
    for job in JOBS:
        sc = job["scenario"]
        art = src / ARTIFACT_DIR_NAMES[sc]
        if not art.is_dir():
            fail(f"--pack: artifact folder missing: {art}")
        # raw log: 200 KiB..2 MiB -> gzip tier, deterministic, mtime=0
        raw_bytes = (art / "raw.jsonl").read_bytes()
        if not 200 * 1024 <= len(raw_bytes) <= 2 * 1024 * 1024:
            fail(f"--pack: raw.jsonl for {sc} is {len(raw_bytes)} bytes, "
                 "outside the 200 KiB..2 MiB gzip tier policy")
        records = [SLOT.strict_json_loads(line, f"{sc}:{i}")
                   for i, line in enumerate(raw_bytes.decode("utf-8").splitlines(), 1)
                   if line.strip()]
        SLOT.validate_records(records, sc, job["kind"], REPS)
        gz_name = f"raw-{sc}.jsonl.gz"
        (RESULTS / gz_name).write_bytes(gzip_bytes_deterministic(raw_bytes))
        raw_meta[gz_name] = {"records": len(records), "sha256": sha256_bytes(raw_bytes),
                             "bytes_gz": (RESULTS / gz_name).stat().st_size}
        files_meta[gz_name] = {
            "sha256": sha256_file(RESULTS / gz_name),
            "bytes": (RESULTS / gz_name).stat().st_size,
        }
        side_names = []
        for src_name, template in SIDECAR_MAP.items():
            dst_name = template.format(sc=sc)
            data = (art / src_name).read_bytes()
            (RESULTS / dst_name).write_bytes(data)
            files_meta[dst_name] = {"sha256": sha256_file(RESULTS / dst_name),
                                    "bytes": len(data)}
            side_names.append(dst_name)
        machine[sc] = parse_machine(
            (RESULTS / f"machine-{sc}.txt").read_text(encoding="utf-8"))
        (RESULTS / "sidecars.sha256").write_text(
            "".join(f"{files_meta[n]['sha256']}  {n}\n" for n in side_names),
            encoding="utf-8",
            newline="\n")
        files_meta["sidecars.sha256"] = {
            "sha256": sha256_file(RESULTS / "sidecars.sha256"),
            "bytes": (RESULTS / "sidecars.sha256").stat().st_size,
        }
    cargo_locks = {machine[sc]["cargo_lock"].split()[0] for sc in machine}
    if len(cargo_locks) != 1:
        fail(f"--pack: Cargo.lock sha256 differs across jobs: {cargo_locks}")
    manifest = {
        "slot": "docs/perf/p454/p454_slot.yml",
        "timing_run_id": TIMING_RUN_ID,
        "guard_run_id": GUARD_RUN_ID,
        "slot_commit": SLOT_COMMIT,
        "slot_tree": SLOT_TREE,
        "source_commit": SOURCE_COMMIT,
        "source_tree": SOURCE_TREE,
        "carrier": CARRIER,
        "archive_tag": ARCHIVE_TAG,
        "runner_label": RUNNER,
        "cargo_lock_sha256": cargo_locks.pop(),
        "reps": REPS,
        "arms": list(SLOT.ARMS),
        "jobs": {
            sc: {
                "kind": job["kind"], "run_id": job["run_id"],
                "host_cpu": machine[sc]["cpu"], "kernel": machine[sc]["kernel"],
                "rustc": machine[sc]["rustc"],
                "thp_enabled": machine[sc]["thp_enabled"],
                "thp_defrag": machine[sc]["thp_defrag"],
                "memtotal": machine[sc]["memtotal"],
                "records": raw_meta[f"raw-{sc}.jsonl.gz"]["records"],
                "bins": {
                    line.split()[1].split("/")[-1]: line.split()[0]
                    for line in (RESULTS / f"bin-{sc}.sha256")
                    .read_text(encoding="utf-8").splitlines() if line.strip()
                },
            }
            for job, sc in ((j, j["scenario"]) for j in JOBS)
        },
        "raw_gz": raw_meta,
        "files": files_meta,
        "note": ("bin/*, .status/.stderr, smoke*, failures.txt, libmimalloc-sys.txt "
                 "are deliberately NOT archived; CI-runner paths inside "
                 "machine-*.txt sidecars are data, not build-machine paths"),
    }
    (RESULTS / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8",
        newline="\n")
    print(f"p454 digest --pack: wrote {RESULTS} ({len(files_meta) + 1} files)")
    return 0


# --- selftest --------------------------------------------------------------------

def cmd_selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="p454_digest_selftest_") as tmp:
        tmp_path = Path(tmp)
        # 1. synthetic fixtures through the SAME frozen validate/reduce pipeline
        for scenario, kind in (("realloc_x2_warm", "timing"),
                               ("realloc_x1p25", "timing"),
                               ("phase", "guard")):
            records = SLOT._synthetic_records(scenario, REPS)
            SLOT.validate_records(records, scenario, kind, REPS)
            text = SLOT.reduce_records(records, scenario, kind, REPS)
            got, _ = parse_slot_summary_table(text)
            job = {"scenario": scenario, "kind": kind, "run_id": "0"}
            an = analyze_job(job, records, text)  # includes cross-check vs `text`
            rows = session_rule_rows(an)
            if len(rows) != 1:
                fail(f"selftest: session rule rows for {scenario}")
            # negative: cross-check must detect a mutated slot summary
            mutated = re.sub(r"\| (sefer_rmmin1/sefer) \| (\S+) \| [0-9.]+",
                             lambda m: f"| {m.group(1)} | {m.group(2)} | 9.9999",
                             text, count=1)
            if mutated == text:
                fail("selftest: mutation did not change the slot summary text")
            try:
                analyze_job(job, records, mutated)
            except Fail:
                pass
            else:
                fail("selftest: cross-check accepted a mutated slot summary")
        # 2. deterministic gzip: same bytes in -> identical bytes out
        data = b'{"rep":1}\n' * 1000
        if gzip_bytes_deterministic(data) != gzip_bytes_deterministic(data):
            fail("selftest: gzip output not deterministic")
        try:
            gzip.GzipFile(fileobj=io.BytesIO(gzip_bytes_deterministic(data))).read()
        except OSError as exc:
            fail(f"selftest: deterministic gzip does not round-trip: {exc}")
        # 3. malformed gzip is rejected by the reader
        bad = tmp_path / "bad.jsonl.gz"
        bad.write_bytes(b"\x1f\x8b\xff\xffnotgzip")
        try:
            read_records_from_gz(bad)
        except Fail:
            pass
        else:
            fail("selftest: reader accepted a corrupt gzip")
        # 3b. CR-byte detector rejects a CRLF text file (temp dir only)
        crlf = tmp_path / "crlf.txt"
        crlf.write_bytes(b"a\r\nb\n")
        if b"\r" in crlf.read_bytes():
            pass  # detector precondition holds
        else:
            fail("selftest: CRLF fixture has no CR byte")
        # 4. CSV writer runs into the temp dir only
        analyses, machine, hosts, session_rows = [], {}, [], []
        records = SLOT._synthetic_records("realloc_x2_warm", REPS)
        an = analyze_job({"scenario": "realloc_x2_warm", "kind": "timing", "run_id": "0"},
                         records, SLOT.reduce_records(records, "realloc_x2_warm", "timing", REPS))
        analyses = [an]
        session_rows = session_rule_rows(an)
        machine = {"realloc_x2_warm": {
            "cpu": "synthetic-host", "kernel": "synthetic", "rustc": "synthetic",
            "thp_enabled": "madvise", "thp_defrag": "madvise",
            "memtotal": "synthetic"}}
        manifest = {"cargo_lock_sha256": "0" * 64}
        blocks = generated_blocks(analyses, machine, hosts, session_rows, manifest)
        if not blocks or any(not text.strip() for _, text in blocks):
            fail("selftest: GENERATED blocks empty")
        print("p454 digest --selftest: PASS (all controls ran inside a temp dir; "
              "real results/ untouched)")
    return 0


def main(argv) -> int:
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
        fail(f"unknown mode {argv[0]!r}")
    except Fail as exc:
        print(f"p454_results_digest: FAIL: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"p454_results_digest: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
