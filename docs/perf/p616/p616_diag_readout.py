#!/usr/bin/env python3
"""P616 realloc x2 warm residual gap readout from the archived P609 diagnostics.

Task #528 (parent card 165); analysis-only, no measurements, no runtime or
default change, `perf(runtime)` is not used. Reads ONLY the committed P609
archive `docs/perf/p609/results/` (manifest.json + sidecars.sha256; every
stored file sha256-verified), decompresses the raw JSONL.gz archives into a
TEMP dir, and derives the diagnostic readout of the three one-host P609 jobs
(`realloc_x2_warm` primary, `realloc_x2_cold` and `realloc_x1p25` controls):
field inventory, per-arm readout, component deltas and the preregistered
X/Y/Z outcome. The FROZEN P609 tooling (`p609_slot_tools.py`, which itself
imports the frozen P454 estimators) is IMPORTED by path and re-used, never
copied; this script additionally cross-checks the recomputed frozen reduce
against each archived `slot_summary-<scenario>.md` line by line (the warm
job's known C1 print diff is the only allowed difference, verdict identical).
Standard library only; no cargo, no judge binary, no network. Run with
`python -B -I -X utf8`.

Modes:
  (default)   verify the archive, extract it into a temp dir, print the
              GENERATED blocks and write the summary CSV
              docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT_summary.csv.
  --check     verify the archive AND that every GENERATED block embedded in
              docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md
              byte-matches this script's regeneration AND that the summary
              CSV on disk byte-matches regeneration. No files are written.
  --selftest  synthetic controls through the SAME pipeline, writing ONLY
              inside a temp dir; the real results/ directory is never
              touched. Median/min-max/delta math, the field-presence check,
              the summary cross-check, the source-token check and the
              X/Y/Z outcome logic (missing split fields -> Z) are exercised.

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import pathlib
import statistics
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PERF = HERE.parent
REPO = PERF.parent.parent
RESULTS = PERF / "p609" / "results"
REPORT = PERF / "P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md"
CSV_OUT = PERF / "P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT_summary.csv"
REPS = 80
MIB = 1 << 20
MARK = "P616-READOUT"
BLOCKS = ["identity", "inventory", "readout", "deltas", "residual", "crosscheck"]

sys.path[:0] = [str(PERF / "p609")]
import p609_slot_tools as SLOT  # noqa: E402,F401  (frozen machinery, imported by path)

JOBS = (
    {"scenario": "realloc_x2_warm", "run_id": "50550668594", "role": "primary"},
    {"scenario": "realloc_x2_cold", "run_id": "50550691100", "role": "control"},
    {"scenario": "realloc_x1p25", "run_id": "50550713661", "role": "control"},
)
EXPECTED_SLOT_COMMIT = "e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06"
EXPECTED_SOURCE_COMMIT = "f6f40e14cec623fe1569c1b4f853d2f0d43a4703"
SUBSTANTIAL_WIN_UPPER = 0.90
SUBSTANTIAL_GAP_UPPER = 1.10
SPLIT_FIELDS = ("user_ms", "kernel_ms", "faults")

SEFER_JUDGE = "examples/p609_global_allocator_shared/sefer_judge.rs"
MI_JUDGE = "examples/p454_global_allocator_shared/mimalloc_judge.rs"
SLOT_YML = "docs/perf/p609/p609_slot.yml"

# (field, [(relative path, 1-based line, token on that line)], absent note)
INVENTORY_SOURCES = [
    ("rep", [(SLOT_YML, 211, "$rep")], None),
    ("schema", [(SEFER_JUDGE, 388, '"schema":"p609-global-allocator-record"'),
                (MI_JUDGE, 58, '"schema":"p454-global-allocator-record"')], None),
    ("schema_version", [(SEFER_JUDGE, 388, '"schema_version":1'),
                        (MI_JUDGE, 58, '"schema_version":1')], None),
    ("entrypoint", [(SEFER_JUDGE, 389, '"entrypoint":"installed_global_allocator"'),
                    (MI_JUDGE, 59, '"entrypoint":"installed_global_allocator"')], None),
    ("scenario", [(SEFER_JUDGE, 390, '"scenario":"{}"'),
                  (MI_JUDGE, 60, '"scenario":"{}"')], None),
    ("arm", [(SEFER_JUDGE, 390, '"arm":"{}"'), (MI_JUDGE, 60, '"arm":"mi"')], None),
    ("binary", [(SEFER_JUDGE, 390, '"binary":"{}"'),
                (MI_JUDGE, 60, '"binary":"p454_global_allocator_mimalloc"')], None),
    ("global_allocator", [(SEFER_JUDGE, 390, '"global_allocator":"SeferAlloc"'),
                          (MI_JUDGE, 61, '"global_allocator":"mimalloc::MiMalloc"')], None),
    ("seed", [(SEFER_JUDGE, 391, '"seed":{}'), (MI_JUDGE, 62, '"seed":{}')], None),
    ("scale", [(SEFER_JUDGE, 391, '"scale":{}'), (MI_JUDGE, 62, '"scale":{}')], None),
    ("ops", [(SEFER_JUDGE, 391, '"ops":{}'), (MI_JUDGE, 62, '"ops":{}')], None),
    ("wall_ns", [(SEFER_JUDGE, 391, '"wall_ns":{}'), (MI_JUDGE, 62, '"wall_ns":{}')], None),
    ("ns_per_op", [(SEFER_JUDGE, 391, '"ns_per_op":{:.4}'),
                   (MI_JUDGE, 62, '"ns_per_op":{:.4}')], None),
    ("peak_rss", [(SEFER_JUDGE, 392, '"peak_rss":{}'), (MI_JUDGE, 63, '"peak_rss":{}')], None),
    ("end_rss", [(SEFER_JUDGE, 392, '"end_rss":{}'), (MI_JUDGE, 63, '"end_rss":{}')], None),
    ("checksum", [(SEFER_JUDGE, 392, '"checksum":{}'), (MI_JUDGE, 63, '"checksum":{}')], None),
    ("process.pid", [(SEFER_JUDGE, 393, '"pid":{}'), (MI_JUDGE, 64, '"pid":{}')], None),
    ("process.isolation", [(SEFER_JUDGE, 393, '"isolation":"one_arm_per_process"'),
                           (MI_JUDGE, 64, '"isolation":"one_arm_per_process"')], None),
    ("anon_huge_pages_kib", [(SEFER_JUDGE, 392, '"anon_huge_pages_kib":{}')], None),
    ("config.requested", [(SEFER_JUDGE, 350, '"requested":{}')], None),
    ("config.resolved", [(SEFER_JUDGE, 350, '"resolved":{}')], None),
    ("config.process", [(SEFER_JUDGE, 350, '"process":{}')], None),
    ("config.requested_min_bytes", [(SEFER_JUDGE, 348, "requested_min_bytes")], None),
    ("config.requested_realloc_min_bytes", [(SEFER_JUDGE, 348, "requested_realloc_min_bytes")], None),
    ("config.config_conflicts_delta", [(SEFER_JUDGE, 351, "config_conflicts_delta")], None),
    ("config.tuple_conflicts_delta", [(SEFER_JUDGE, 351, "tuple_conflicts_delta")], None),
    ("path_oracle.observer_name", [(SEFER_JUDGE, 396, '"observer_name":{}')], None),
    ("path_oracle.observer_count", [(SEFER_JUDGE, 397, '"observer_count":{}')], None),
    ("realloc_counters.realloc_calls", [(SEFER_JUDGE, 367, "realloc_calls")], None),
    ("realloc_counters.realloc_inplace", [(SEFER_JUDGE, 367, "realloc_inplace")], None),
    ("realloc_counters.realloc_move_dest_small", [(SEFER_JUDGE, 367, "realloc_move_dest_small")], None),
    ("realloc_counters.realloc_move_dest_large_realloc_move",
     [(SEFER_JUDGE, 368, "realloc_move_dest_large_realloc_move")], None),
    ("realloc_counters.realloc_move_dest_large_alloc",
     [(SEFER_JUDGE, 368, "realloc_move_dest_large_alloc")], None),
    ("realloc_counters.realloc_move_bytes", [(SEFER_JUDGE, 369, "realloc_move_bytes")], None),
    ("realloc_counters.realloc_move_origin_realloc_move",
     [(SEFER_JUDGE, 369, "realloc_move_origin_realloc_move")], None),
    ("realloc_counters.realloc_move_origin_alloc",
     [(SEFER_JUDGE, 370, "realloc_move_origin_alloc")], None),
    ("realloc_advice_attempts", [(SEFER_JUDGE, 399, "realloc_advice_attempts")], None),
    ("realloc_advice_applicable", [(SEFER_JUDGE, 399, "realloc_advice_applicable")], None),
    ("user_ms", [], "not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`"),
    ("kernel_ms", [], "not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`"),
    ("faults", [], "not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`"),
    ("thp_req", [], "not emitted; no VMA/smaps THP request-resolution field in either judge"),
    ("thp_res", [], "not emitted; no VMA/smaps THP request-resolution field in either judge"),
    ("madvise_calls", [], "not emitted; only the ReallocMove fresh-advice attempt counter exists (`path_oracle.observer_count`, `examples/p609_global_allocator_shared/sefer_judge.rs:298`)"),
    ("munmap_calls", [], "not emitted; no release call counts in the record"),
    ("large_cache_hits", [], "not emitted by design: `examples/p609_global_allocator_shared/sefer_judge.rs:23`"),
    ("span_usable", [], "not emitted; no per-rep OPT-G decline geometry or decline reason"),
    ("per_step_sizes", [], "not emitted; only aggregate realloc counters over the timed window"),
]

ABSENT_CITATIONS = [
    ("examples/g1_wild_judge/enabled.rs", 692, "user_ms"),
    ("examples/g1_wild_judge/metrics.rs", 86, "cpu_and_faults"),
    (SEFER_JUDGE, 23, "NO large-cache-hit field"),
    (SEFER_JUDGE, 298, "advice_attempts"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def g(v):
    return "%g" % v


def f0(v):
    return "%.0f" % v


def f1(v):
    return "%.1f" % v


def f3(v):
    return "%.3f" % v


def sg(v):
    return ("+%g" % v) if v >= 0 else ("%g" % v)


def sf0(v):
    return ("+%.0f" % v) if v >= 0 else ("%.0f" % v)


def sf1(v):
    return ("+%.1f" % v) if v >= 0 else ("%.1f" % v)


def sf3(v):
    return ("+%.3f" % v) if v >= 0 else ("%.3f" % v)


def get(r, path):
    cur = r
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def check_source(rel: str, line: int, token: str) -> None:
    p = REPO / rel
    if not p.is_file():
        raise SystemExit("FAIL: inventory source missing %s" % rel)
    lines = p.read_text(encoding="utf-8").splitlines()
    if not (1 <= line <= len(lines)):
        raise SystemExit("FAIL: %s:%d out of range" % (rel, line))
    if token not in lines[line - 1]:
        raise SystemExit("FAIL: token %r not on %s:%d" % (token, rel, line))


def verify_inventory_sources() -> None:
    for _, sources, _ in INVENTORY_SOURCES:
        for rel, line, token in sources:
            check_source(rel, line, token)
    for rel, line, token in ABSENT_CITATIONS:
        check_source(rel, line, token)


def verify_results_dir():
    if not (RESULTS / "manifest.json").is_file():
        raise SystemExit("FAIL: missing manifest: %s" % (RESULTS / "manifest.json"))
    manifest = json.loads((RESULTS / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("slot_commit") != EXPECTED_SLOT_COMMIT:
        raise SystemExit("FAIL: manifest slot_commit mismatch")
    if manifest.get("source_commit") != EXPECTED_SOURCE_COMMIT:
        raise SystemExit("FAIL: manifest source_commit mismatch")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise SystemExit("FAIL: manifest files missing")
    for name, meta in sorted(files.items()):
        path = RESULTS / name
        if not path.is_file():
            raise SystemExit("FAIL: manifest file missing: %s" % name)
        raw = path.read_bytes()
        if len(raw) != meta.get("bytes"):
            raise SystemExit("FAIL: byte size mismatch vs manifest.json: %s" % name)
        if sha256_bytes(raw) != meta.get("sha256"):
            raise SystemExit("FAIL: sha256 mismatch vs manifest.json: %s" % name)
        if not name.endswith(".gz") and b"\r" in raw:
            raise SystemExit("FAIL: CR byte in results file: %s" % name)
    sc = RESULTS / "sidecars.sha256"
    if not sc.is_file():
        raise SystemExit("FAIL: missing sidecars.sha256")
    n_side = 0
    for line in sc.read_text(encoding="utf-8").splitlines():
        parts = line.split(None, 1)
        if len(parts) != 2 or not parts[1].startswith("*"):
            raise SystemExit("FAIL: malformed sidecars.sha256 line %r" % line)
        name = parts[1][1:]
        path = RESULTS / name
        if not path.is_file() or sha256_bytes(path.read_bytes()) != parts[0]:
            raise SystemExit("FAIL: sha256 mismatch vs sidecars.sha256: %s" % name)
        n_side += 1
    jobs = {j.get("scenario"): j for j in manifest.get("jobs", [])}
    for job in JOBS:
        mj = jobs.get(job["scenario"])
        if mj is None:
            raise SystemExit("FAIL: manifest missing job %s" % job["scenario"])
        if mj.get("run_id") != job["run_id"] or mj.get("role") != job["role"]:
            raise SystemExit("FAIL: manifest run/role mismatch for %s" % job["scenario"])
        if mj.get("raw_records") != REPS * len(SLOT.ARMS):
            raise SystemExit("FAIL: manifest raw_records mismatch for %s" % job["scenario"])
        machine = (RESULTS / ("machine-%s.txt" % job["scenario"])).read_text(encoding="utf-8")
        lines = machine.splitlines()

        def mfield(prefix):
            for ln in lines:
                if ln.startswith(prefix):
                    return ln[len(prefix):].strip()
            raise SystemExit("FAIL: machine sidecar missing %r for %s" % (prefix, job["scenario"]))

        if mfield("cpu:") != mj.get("host_cpu"):
            raise SystemExit("FAIL: host_cpu mismatch for %s" % job["scenario"])
        if mfield("kernel:") != mj.get("host_kernel"):
            raise SystemExit("FAIL: host_kernel mismatch for %s" % job["scenario"])
        if mfield("THP enabled:") != mj.get("thp_enabled"):
            raise SystemExit("FAIL: thp_enabled mismatch for %s" % job["scenario"])
        if mfield("THP defrag:") != mj.get("thp_defrag"):
            raise SystemExit("FAIL: thp_defrag mismatch for %s" % job["scenario"])
        if not any(ln.startswith("MemTotal:") for ln in lines):
            raise SystemExit("FAIL: machine sidecar missing MemTotal for %s" % job["scenario"])
        if "features: production internals bench-internals" not in lines:
            raise SystemExit("FAIL: machine sidecar features mismatch for %s" % job["scenario"])
        if ("git HEAD: " + EXPECTED_SLOT_COMMIT) not in lines:
            raise SystemExit("FAIL: machine sidecar git HEAD mismatch for %s" % job["scenario"])
        if not any(ln.startswith("Cargo.lock SHA-256: ") and manifest.get("cargo_lock_sha256", "") in ln for ln in lines):
            raise SystemExit("FAIL: machine sidecar Cargo.lock sha mismatch for %s" % job["scenario"])
    return manifest, n_side


def extract_raw(dest: pathlib.Path) -> None:
    for job in JOBS:
        gz = RESULTS / ("raw-%s.jsonl.gz" % job["scenario"])
        raw = gzip.decompress(gz.read_bytes())
        (dest / ("raw-%s.jsonl" % job["scenario"])).write_bytes(raw)


def load_records(path: pathlib.Path):
    recs = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            rec = SLOT.strict_json_loads(line, "%s:%d" % (path.name, lineno))
            if not isinstance(rec, dict):
                raise SystemExit("FAIL: %s:%d record is not a JSON object" % (path.name, lineno))
            recs.append(rec)
    return recs


def check_summary_lines(archived: str, recomputed: str, scenario: str) -> int:
    a_lines = archived.splitlines()
    r_lines = recomputed.splitlines()
    if len(a_lines) != len(r_lines):
        raise SystemExit("FAIL: %s summary line count %d != archived %d" % (scenario, len(r_lines), len(a_lines)))
    diffs = []
    for idx, (a, r) in enumerate(zip(a_lines, r_lines)):
        if a != r:
            diffs.append((idx, a, r))
    if scenario == "realloc_x2_warm":
        if len(diffs) != 1:
            raise SystemExit("FAIL: warm summary expected exactly one diff (C1 print), got %d" % len(diffs))
        _, a, r = diffs[0]
        if not a.startswith("- C1 (H1") or not r.startswith("- C1 (H1"):
            raise SystemExit("FAIL: warm summary diff is not the C1 line")
        if "covers 1.0" not in a or "does NOT cover 1.0" not in r:
            raise SystemExit("FAIL: warm summary diff is not the known C1 print fix")
        if a.split("-> ")[-1] != r.split("-> ")[-1]:
            raise SystemExit("FAIL: warm C1 verdict changed between archived summary and recomputation")
    elif diffs:
        raise SystemExit("FAIL: %s summary differs from archived at line %d" % (scenario, diffs[0][0]))
    return len(diffs)


def analyze_job(job, mj, dest: pathlib.Path):
    scenario = job["scenario"]
    records = load_records(dest / ("raw-%s.jsonl" % scenario))
    SLOT.validate_records(records, scenario, "timing", REPS)
    by = {(r["rep"], r["arm"]): r for r in records}
    recomputed = SLOT.reduce_records(records, scenario, "timing", REPS, None)
    archived = (RESULTS / ("slot_summary-%s.md" % scenario)).read_text(encoding="utf-8")
    diff_count = check_summary_lines(archived, recomputed, scenario)
    tcrit = SLOT.tcrit_975(REPS - 1)
    ratio_defs = [
        ("sefer_hpbmin1", "sefer"),
        ("sefer_hpbmin1", "sefer_rmmin1"),
        ("sefer_rmmin1", "sefer"),
        ("sefer", "mi"),
        ("sefer_hpbmin1", "mi"),
        ("sefer_rmmin1", "mi"),
    ]
    ratios = []
    for num, den in ratio_defs:
        point, low, high = SLOT._ratio_ci(by, REPS, num, den, tcrit)
        assert low <= point <= high
        if scenario == "realloc_x2_warm":
            role = "primary" if (num, den) in (("sefer_hpbmin1", "sefer"), ("sefer_hpbmin1", "sefer_rmmin1")) else "context"
        else:
            role = "informational" if (num, den) in (("sefer_hpbmin1", "sefer"), ("sefer_hpbmin1", "sefer_rmmin1")) else "context"
        ratios.append({"num": num, "den": den, "role": role, "point": point, "low": low, "high": high})
    return {"job": job, "mj": mj, "records": records, "by": by, "diff_count": diff_count, "ratios": ratios}


def arm_recs(a, arm: str):
    return [r for r in a["records"] if r["arm"] == arm]


def med_val(recs, field: str):
    vals = [get(r, field) for r in recs]
    if any(v is None for v in vals):
        return None
    return statistics.median(vals)


def med_range(recs, field: str, fmt) -> str:
    vals = [get(r, field) for r in recs]
    if any(v is None for v in vals):
        return "n/a"
    m = statistics.median(vals)
    return "%s [%s..%s]" % (fmt(m), fmt(min(vals)), fmt(max(vals)))


def presence_label(recs, field: str) -> str:
    counts = {}
    for arm in SLOT.ARMS:
        rs = [r for r in recs if r["arm"] == arm]
        nn = sum(1 for r in rs if get(r, field) is not None)
        counts[arm] = (nn, len(rs))
    all_nn = sum(v[0] for v in counts.values())
    all_tot = sum(v[1] for v in counts.values())
    if all_nn == 0:
        return "NO (0/%d)" % all_tot
    if all_nn == all_tot:
        return "YES (%d/%d)" % (all_nn, all_tot)
    se_nn = sum(counts[a][0] for a in SLOT.SEFER_ARMS)
    se_tot = sum(counts[a][1] for a in SLOT.SEFER_ARMS)
    mi_nn, mi_tot = counts["mi"]
    if se_nn == se_tot and mi_nn == 0:
        return "SEFER ONLY (%d/%d; %d/%d mi)" % (all_nn, all_tot, mi_nn, mi_tot)
    return "PARTIAL (%d/%d)" % (all_nn, all_tot)


def render_identity(manifest, n_side: int, ans) -> str:
    jobs = {j["scenario"]: j for j in manifest["jobs"]}
    lines = [
        "### P609 archive identity (GENERATED; three one-host jobs, never merged)",
        "",
        "- slot commit: %s; source commit (origin/main): %s" % (manifest["slot_commit"], manifest["source_commit"]),
        "- carrier: %s; archive tag: %s; runner: %s" % (manifest["carrier"], manifest["archive_tag"], manifest["runner"]),
        "- archive dir verified: `docs/perf/p609/results/` -- %d stored files sha256+bytes vs manifest.json, sidecars.sha256 verified (%d entries); raw JSONL.gz decompressed into a temp dir; every text file CR = 0; frozen `p609_slot_tools.validate_records` passed on %d records (%d per job)" % (len(manifest["files"]), n_side, sum(len(a["records"]) for a in ans), REPS * len(SLOT.ARMS)),
    ]
    for job in JOBS:
        mj = jobs[job["scenario"]]
        lines.append(
            "- %s job: run id %s, scenario %s (%s), host %s; %s; THP enabled %s; THP defrag %s; %d records (%d paired reps x %d arms)"
            % (job["scenario"], job["run_id"], job["scenario"], job["role"], mj["host_cpu"], mj["host_kernel"],
               mj["thp_enabled"], mj["thp_defrag"], mj["raw_records"], REPS, len(SLOT.ARMS)))
    lines.append(
        "- machine sidecars (all three jobs): features `production internals bench-internals`, git HEAD == %s, Cargo.lock SHA-256 == %s, cpu/kernel/MemTotal/THP lines match the manifest jobs"
        % (EXPECTED_SLOT_COMMIT, manifest["cargo_lock_sha256"]))
    return "\n".join(lines)


def render_inventory(ans) -> str:
    all_recs = [r for a in ans for r in a["records"]]
    lines = [
        "Field presence over ALL %d P609 records (3 jobs x %d; present = non-null in every record; SEFER ONLY = non-null in all Sefer records and null/absent on all mi records):"
        % (len(all_recs), REPS * len(SLOT.ARMS)),
        "",
        "| field | present | source (producer) |",
        "|---|---|---|",
    ]
    for field, sources, note in INVENTORY_SOURCES:
        label = presence_label(all_recs, field)
        if sources:
            src = "; ".join("`%s:%d`" % (rel, line) for rel, line, _ in sources)
        else:
            src = "— (absent; %s)" % note
        lines.append("| `%s` | %s | %s |" % (field, label, src))
    lines.append("")
    lines.append(
        "Absent from the P609 record form (question asked, data does not have): `user_ms` / `kernel_ms` / `faults` "
        "(the G1 judge's per-process CPU/fault reader exists only at the other judge layer, `examples/g1_wild_judge/metrics.rs:86`); "
        "VMA/smaps THP request-resolution fields; `madvise`/`munmap` call counts (only the ReallocMove fresh-advice attempt counter exists); "
        "Large-cache hit/miss counts (`examples/p609_global_allocator_shared/sefer_judge.rs:23`); per-step geometry or OPT-G decline reasons; "
        "per-rep timing intervals for diagnostic fields.")
    return "\n".join(lines)


def render_readout(ans) -> str:
    lines = [
        "Per-job diagnostic readout, n = %d paired reps per arm. Clean timing series: ns_per_op = wall_ns / ops "
        "(paired Student-t 95%% intervals are in the `deltas` block); diagnostic counters/gauges below are exact per-rep "
        "values reported as median [min..max] (NO intervals: each field is a census, counter or coverage proxy). "
        "`user_ms` / `kernel_ms` / `faults` are NOT in any P609 record (see `inventory`) -> no user/kernel/fault split is derived here." % REPS,
        "",
    ]
    for a in ans:
        s = a["job"]["scenario"]
        role = a["job"]["role"]
        mj = a["mj"]
        lines.append("### %s (%s; host %s; %d paired reps x %d arms)" % (s, role, mj["host_cpu"], REPS, len(SLOT.ARMS)))
        lines.append("")
        lines.append("| arm | n | ops | ns_per_op med [min..max] | wall_ns med [min..max] | peak_rss MiB med | anon_huge_pages_kib med [min..max] | fresh-advice attempts med [min..max] (reps>0) |")
        lines.append("|---|---:|---:|---|---|---:|---|---|")
        for arm in SLOT.ARMS:
            rs = arm_recs(a, arm)
            n = len(rs)
            ops = med_range(rs, "ops", g)
            ns = med_range(rs, "ns_per_op", f1)
            wall = med_range(rs, "wall_ns", f0)
            peak = med_val(rs, "peak_rss")
            peak_s = "%.3f" % (peak / MIB) if peak is not None else "n/a"
            if arm == "mi":
                ahp = "n/a (no field)"
                adv = "n/a (no observer)"
            else:
                ahp = med_range(rs, "anon_huge_pages_kib", g)
                adv_r = med_range(rs, "realloc_advice_attempts", g)
                pos = sum(1 for r in rs if (get(r, "path_oracle.observer_count") or 0) > 0)
                adv = "%s (%d/%d)" % (adv_r, pos, n)
            lines.append("| `%s` | %d | %s | %s | %s | %s | %s | %s |" % (arm, n, ops, ns, wall, peak_s, ahp, adv))
        lines.append("")
        lines.append("Path census (Sefer arms only; the frozen P454 `mi` record carries null counters and no observer):")
        lines.append("")
        lines.append("| arm | realloc_calls | inplace | move_dest_small | move_dest_large_realloc_move | move_dest_large_alloc | move_bytes | origin_realloc_move | origin_alloc |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for arm in SLOT.ARMS:
            if arm == "mi":
                lines.append("| `mi` | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
                continue
            rs = arm_recs(a, arm)
            lines.append("| `%s` | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                arm,
                med_range(rs, "realloc_counters.realloc_calls", g),
                med_range(rs, "realloc_counters.realloc_inplace", g),
                med_range(rs, "realloc_counters.realloc_move_dest_small", g),
                med_range(rs, "realloc_counters.realloc_move_dest_large_realloc_move", g),
                med_range(rs, "realloc_counters.realloc_move_dest_large_alloc", g),
                med_range(rs, "realloc_counters.realloc_move_bytes", g),
                med_range(rs, "realloc_counters.realloc_move_origin_realloc_move", g),
                med_range(rs, "realloc_counters.realloc_move_origin_alloc", g)))
        lines.append("")
    app_parts = []
    for a in ans:
        s = a["job"]["scenario"]
        per = []
        for arm in SLOT.SEFER_ARMS:
            rs = arm_recs(a, arm)
            k = sum(1 for r in rs if r["path_oracle"]["advice_applicable"])
            per.append("%s %d/%d" % (arm, k, len(rs)))
        app_parts.append("%s: %s" % (s, ", ".join(per)))
    srecs_all = [r for a in ans for r in a["records"] if r["arm"] in SLOT.SEFER_ARMS]
    conf_ok = sum(1 for r in srecs_all if get(r, "config.config_conflicts_delta") == 0 and get(r, "config.tuple_conflicts_delta") == 0)
    lines.append(
        "Notes: `path_oracle.advice_applicable` true counts (an oracle-applicability marker, NOT an advice-activity flag): %s; "
        "`path_oracle.observer_count` is the ReallocMove fresh-advice attempts per rep in the table above. "
        "`config.config_conflicts_delta` and `config.tuple_conflicts_delta` are 0 in %d/%d Sefer records across the three jobs."
        % ("; ".join(app_parts), conf_ok, len(srecs_all)))
    return "\n".join(lines)


def med_of(a, arm: str, field: str):
    return med_val(arm_recs(a, arm), field)


def delta_cell(a, arm_a: str, arm_b: str, field: str, fmt, scale: float = 1.0) -> str:
    ma = med_of(a, arm_a, field)
    mb = med_of(a, arm_b, field)
    if ma is None or mb is None:
        return "n/a (field absent)"
    return fmt((ma - mb) / scale)


def ratio_of(a, num: str, den: str):
    for r in a["ratios"]:
        if r["num"] == num and r["den"] == den:
            return r
    raise SystemExit("FAIL: ratio %s/%s missing" % (num, den))


def census_tuple(r) -> tuple:
    keys = ("realloc_calls", "realloc_inplace", "realloc_move_dest_small",
            "realloc_move_dest_large_realloc_move", "realloc_move_dest_large_alloc",
            "realloc_move_bytes", "realloc_move_origin_realloc_move", "realloc_move_origin_alloc")
    return tuple(get(r["realloc_counters"], k) for k in keys)


def census_identity(a):
    ident = 0
    total = 0
    for rep in range(1, REPS + 1):
        total += 1
        vals = {census_tuple(a["by"][(rep, arm)]) for arm in SLOT.SEFER_ARMS}
        if len(vals) == 1:
            ident += 1
    return ident, total


def render_deltas(ans) -> str:
    lines = [
        "Component ratios and deltas per job (paired per-rep log-ratio geometric mean, Student-t 95%% interval, df = %d; "
        "within ONE job only, hosts and jobs never pooled; DERIVED FROM THE ARCHIVED P609 RECORDS)." % (REPS - 1),
        "",
    ]
    for a in ans:
        s = a["job"]["scenario"]
        role = a["job"]["role"]
        lines.append("### %s (%s)" % (s, role))
        lines.append("")
        lines.append("| ratio | role | point [95% interval] |")
        lines.append("|---|---|---|")
        for r in a["ratios"]:
            lines.append("| %s/%s | %s | %.4f [%.4f; %.4f] |"
                         % (r["num"], r["den"], r["role"], r["point"], r["low"], r["high"]))
        lines.append("")
        lines.append("| component (median-of-arm difference) | sefer_hpbmin1 - mi | sefer_hpbmin1 - sefer |")
        lines.append("|---|---|---|")
        rows = [
            ("ns_per_op (ns/op)", "ns_per_op", sf1, 1.0),
            ("wall_ns (ns)", "wall_ns", sf0, 1.0),
            ("peak_rss (MiB)", "peak_rss", sf3, float(MIB)),
            ("anon_huge_pages_kib (KiB)", "anon_huge_pages_kib", sg, 1.0),
            ("fresh-advice attempts (per rep)", "realloc_advice_attempts", sg, 1.0),
            ("realloc_calls (per rep)", "realloc_counters.realloc_calls", sg, 1.0),
            ("realloc_inplace (per rep)", "realloc_counters.realloc_inplace", sg, 1.0),
            ("realloc_move_dest_small (per rep)", "realloc_counters.realloc_move_dest_small", sg, 1.0),
            ("realloc_move_dest_large_realloc_move (per rep)", "realloc_counters.realloc_move_dest_large_realloc_move", sg, 1.0),
            ("realloc_move_dest_large_alloc (per rep)", "realloc_counters.realloc_move_dest_large_alloc", sg, 1.0),
            ("realloc_move_bytes (bytes per rep)", "realloc_counters.realloc_move_bytes", sg, 1.0),
        ]
        for label, field, fmt, scale in rows:
            lines.append("| %s | %s | %s |" % (
                label,
                delta_cell(a, "sefer_hpbmin1", "mi", field, fmt, scale),
                delta_cell(a, "sefer_hpbmin1", "sefer", field, fmt, scale)))
        lines.append("| `user_ms` / `kernel_ms` / `faults` | NOT AVAILABLE (absent) | NOT AVAILABLE (absent) |")
        mh = med_of(a, "sefer_hpbmin1", "ns_per_op")
        mm = med_of(a, "mi", "ns_per_op")
        d_ns = mh - mm
        assert abs(d_ns - (mh - mm)) == 0.0
        ident, total = census_identity(a)
        r_hs = ratio_of(a, "sefer_hpbmin1", "sefer")
        r_hm = ratio_of(a, "sefer_hpbmin1", "mi")
        win = r_hs["high"] <= SUBSTANTIAL_WIN_UPPER
        gap = r_hm["high"] > SUBSTANTIAL_GAP_UPPER
        lines.append("")
        lines.append("- hpbmin1 - mi wall residual: median-of-arm ns_per_op difference %s ns/op (denominator); kernel/fault share NOT COMPUTABLE (no `kernel_ms`/`faults` fields); user-space share NOT COMPUTABLE (no `user_ms` field)." % sf1(d_ns))
        lines.append("- path census across the three Sefer arms: identical in %d/%d reps on every counter field (per-rep tuple of all 8 counters)." % (ident, total))
        lines.append("- substantial threshold (>= 10%% on the UPPER bound of the paired 95%% interval): sefer_hpbmin1/sefer upper %.4f <= %.2f: %s; sefer_hpbmin1/mi upper %.4f > %.2f: %s."
                     % (r_hs["high"], SUBSTANTIAL_WIN_UPPER, "YES (substantial improvement)" if win else "no",
                        r_hm["high"], SUBSTANTIAL_GAP_UPPER, "YES (remaining gap substantial)" if gap else "no"))
        lines.append("")
    return "\n".join(lines)


def decide_outcome(a, reps: int) -> dict:
    by = a["by"]
    for rep in range(1, reps + 1):
        for arm in SLOT.ARMS:
            r = by.get((rep, arm))
            if r is None:
                return {"outcome": "Z", "present": False,
                        "reason": "data insufficient: record missing (rep %d arm %s)" % (rep, arm)}
            for f in SPLIT_FIELDS:
                if get(r, f) is None:
                    return {"outcome": "Z", "present": False,
                            "reason": "data insufficient: `%s` is absent from the P609 record form (first missing: rep %d arm %s); the kernel/fault vs user-space split cannot be computed" % (f, rep, arm)}

    def m(arm, f):
        return statistics.median(get(by[(rep, arm)], f) for rep in range(1, reps + 1))

    dk = m("sefer_hpbmin1", "kernel_ms") - m("mi", "kernel_ms")
    du = m("sefer_hpbmin1", "user_ms") - m("mi", "user_ms")
    base = dk + du
    if base <= 0:
        return {"outcome": "Z", "present": True,
                "reason": "split fields present but the sefer_hpbmin1-vs-mi user+kernel median delta is non-positive (%.3f ms)" % base}
    outcome = "X" if dk > du else "Y"
    return {"outcome": outcome, "present": True,
            "reason": "kernel_ms median delta %+.3f ms vs user_ms median delta %+.3f ms (denominator = their sum %+.3f ms)" % (dk, du, base)}


def render_residual(ans) -> str:
    warm = ans[0]
    tot = sum(len(a["records"]) for a in ans)
    pres_parts = []
    for f in SPLIT_FIELDS:
        n = sum(1 for a in ans for r in a["records"] if get(r, f) is not None)
        pres_parts.append("`%s` %d/%d records" % (f, n, tot))
    out = decide_outcome(warm, REPS)
    lines = [
        "### Preregistered next-step outcome X/Y/Z (GENERATED; verdict derived from the archived fields)",
        "",
        "- split fields needed for X vs Y: " + "; ".join(pres_parts) + " (the three jobs: %d records total)" % tot,
        "- kernel/fault share of the sefer_hpbmin1-vs-mi residual: %s" % ("NOT COMPUTABLE (no `kernel_ms` / `faults` fields)" if not out["present"] else "computed in the reason below"),
        "- outcome: %s -- %s" % (out["outcome"], out["reason"]),
    ]
    return "\n".join(lines)


def render_crosscheck(ans, cold_med) -> str:
    warm = ans[0]
    decision = SLOT.reduce_records(warm["records"], "realloc_x2_warm", "timing", REPS, cold_med)
    crit = "C5 residual (no criterion fired)" if "- C5 residual" in decision else "a criterion fired (PRIORITY line present)"
    if ans[0]["diff_count"] != 1:
        raise SystemExit("FAIL: warm diff count %d != 1" % ans[0]["diff_count"])
    if ans[1]["diff_count"] != 0 or ans[2]["diff_count"] != 0:
        raise SystemExit("FAIL: control job summary not byte-identical")
    lines = [
        "### Archived summary crosscheck (GENERATED; recomputed frozen p609_slot_tools.reduce vs archived slot_summary-<scenario>.md, line by line)",
        "",
        "- realloc_x2_warm: %d line differs -- exactly the C1 print line (archived \"covers 1.0\"; fixed tool \"does NOT cover 1.0\"), verdict identical; every other line byte-matches" % ans[0]["diff_count"],
        "- realloc_x2_cold: %d lines differ (byte-identical)" % ans[1]["diff_count"],
        "- realloc_x1p25: %d lines differ (byte-identical)" % ans[2]["diff_count"],
        "- warm C1-C5 re-evaluated with the cold job's plain-sefer fresh-advice census median %s: %s" % ("%g" % cold_med, crit),
    ]
    return "\n".join(lines)


def write_csv(ans) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["record_type", "run_id", "scenario", "job_role", "host_cpu", "arm", "item", "role",
                "n", "median", "min", "max", "point_low", "point", "point_high", "commit"])
    arm_fields = [
        ("ops", "ops", g), ("ns_per_op", "ns_per_op", f1), ("wall_ns", "wall_ns", f0),
        ("peak_rss", "peak_rss", g), ("end_rss", "end_rss", g),
        ("anon_huge_pages_kib", "anon_huge_pages_kib", g),
        ("realloc_advice_attempts", "realloc_advice_attempts", g),
        ("realloc_calls", "realloc_counters.realloc_calls", g),
        ("inplace", "realloc_counters.realloc_inplace", g),
        ("move_dest_small", "realloc_counters.realloc_move_dest_small", g),
        ("move_dest_large_realloc_move", "realloc_counters.realloc_move_dest_large_realloc_move", g),
        ("move_dest_large_alloc", "realloc_counters.realloc_move_dest_large_alloc", g),
        ("move_bytes", "realloc_counters.realloc_move_bytes", g),
        ("origin_realloc_move", "realloc_counters.realloc_move_origin_realloc_move", g),
        ("origin_alloc", "realloc_counters.realloc_move_origin_alloc", g),
    ]
    for a in ans:
        job = a["job"]
        cpu = a["mj"]["host_cpu"]
        for arm in SLOT.ARMS:
            rs = arm_recs(a, arm)
            n = len(rs)
            for name, path, fmt in arm_fields:
                vals = [get(r, path) for r in rs]
                if any(v is None for v in vals):
                    w.writerow(["arm_field", job["run_id"], job["scenario"], job["role"], cpu, arm, name, "",
                                n, "", "", "", "", "", "", EXPECTED_SOURCE_COMMIT])
                else:
                    w.writerow(["arm_field", job["run_id"], job["scenario"], job["role"], cpu, arm, name, "",
                                n, fmt(statistics.median(vals)), fmt(min(vals)), fmt(max(vals)),
                                "", "", "", EXPECTED_SOURCE_COMMIT])
        for r in a["ratios"]:
            w.writerow(["ratio", job["run_id"], job["scenario"], job["role"], cpu, "",
                        "%s/%s" % (r["num"], r["den"]), r["role"], REPS, "", "", "",
                        "%.4f" % r["low"], "%.4f" % r["point"], "%.4f" % r["high"], EXPECTED_SOURCE_COMMIT])
    return buf.getvalue()


def load_all():
    manifest, n_side = verify_results_dir()
    verify_inventory_sources()
    with tempfile.TemporaryDirectory(prefix="p616_diag_readout_") as td:
        dest = pathlib.Path(td)
        extract_raw(dest)
        mjobs = {j["scenario"]: j for j in manifest["jobs"]}
        ans = [analyze_job(job, mjobs[job["scenario"]], dest) for job in JOBS]
    cold_med = statistics.median(
        ans[1]["by"][(rep, "sefer")]["path_oracle"]["observer_count"] for rep in range(1, REPS + 1))
    blocks = {
        "identity": render_identity(manifest, n_side, ans),
        "inventory": render_inventory(ans),
        "readout": render_readout(ans),
        "deltas": render_deltas(ans),
        "residual": render_residual(ans),
        "crosscheck": render_crosscheck(ans, cold_med),
    }
    return blocks, write_csv(ans)


def block_text(name: str, body: str) -> str:
    return ("<!-- GENERATED:%s:%s BEGIN -->\n%s\n<!-- GENERATED:%s:%s END -->"
            % (MARK, name, body, MARK, name))


def splice(doc: str, blocks: dict) -> str:
    for name in BLOCKS:
        begin = "<!-- GENERATED:%s:%s BEGIN -->" % (MARK, name)
        end = "<!-- GENERATED:%s:%s END -->" % (MARK, name)
        i = doc.find(begin)
        j = doc.find(end)
        if i < 0 or j < 0 or j < i:
            raise SystemExit("FAIL: doc missing markers for %s" % name)
        doc = doc[:i] + block_text(name, blocks[name]) + doc[j + len(end):]
    return doc


def selftest() -> None:
    verify_inventory_sources()
    try:
        check_source(SEFER_JUDGE, 388, "definitely-not-on-the-line")
        raise AssertionError("selftest: bad source token accepted")
    except SystemExit as e:
        assert "FAIL" in str(e)
    recs = SLOT._synthetic_records("realloc_x2_warm", 6)
    by = {(r["rep"], r["arm"]): r for r in recs}
    assert presence_label(recs, "user_ms") == "NO (0/24)"
    assert presence_label(recs, "anon_huge_pages_kib").startswith("SEFER ONLY (18/24; 0/6 mi)")
    assert presence_label(recs, "wall_ns").startswith("YES (24/24)")
    assert med_range([r for r in recs if r["arm"] == "sefer"], "ops", g) == "18 [18..18]"
    mh = med_val([r for r in recs if r["arm"] == "sefer_hpbmin1"], "ns_per_op")
    mm = med_val([r for r in recs if r["arm"] == "mi"], "ns_per_op")
    assert mh is not None and mm is not None and mh < mm
    out_z = decide_outcome({"by": by}, 6)
    assert out_z["outcome"] == "Z" and not out_z["present"]
    for r in recs:
        r["faults"] = 10
        r["kernel_ms"] = 100 if r["arm"] != "sefer_hpbmin1" else 500
        r["user_ms"] = 50
    out_x = decide_outcome({"by": {(r["rep"], r["arm"]): r for r in recs}}, 6)
    assert out_x["outcome"] == "X", out_x
    for r in recs:
        r["kernel_ms"] = 100
        r["user_ms"] = 500 if r["arm"] == "sefer_hpbmin1" else 100
    out_y = decide_outcome({"by": {(r["rep"], r["arm"]): r for r in recs}}, 6)
    assert out_y["outcome"] == "Y", out_y
    rendered = SLOT.reduce_records(SLOT._synthetic_records("realloc_x2_cold", 6), "realloc_x2_cold", "timing", 6)
    assert check_summary_lines(rendered, rendered, "realloc_x2_cold") == 0
    mutated = rendered.replace("# P609 job summary", "# P609 JOB summary", 1)
    assert mutated != rendered
    try:
        check_summary_lines(rendered, mutated, "realloc_x2_cold")
        raise AssertionError("selftest: mutated summary accepted")
    except SystemExit as e:
        assert "FAIL" in str(e)
    archived = "- C1 (H1): x covers 1.0 -> does not fire\n- C2: y -> does not fire\n"
    fixed = archived.replace("covers 1.0", "does NOT cover 1.0")
    assert check_summary_lines(archived, fixed, "realloc_x2_warm") == 1
    changed = fixed.replace("does not fire", "FIRES", 1)
    try:
        check_summary_lines(archived, changed, "realloc_x2_warm")
        raise AssertionError("selftest: changed C1 verdict accepted")
    except SystemExit as e:
        assert "FAIL" in str(e)
    print("SELFTEST PASS")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    blocks, csv_text = load_all()
    if args.check:
        doc = REPORT.read_text(encoding="utf-8")
        expect = splice(doc, blocks)
        if doc != expect:
            raise SystemExit("FAIL: GENERATED blocks do not match regeneration")
        if CSV_OUT.read_text(encoding="utf-8") != csv_text:
            raise SystemExit("FAIL: summary CSV does not match regeneration")
        print("CHECK PASS")
        return
    for name in BLOCKS:
        print(block_text(name, blocks[name]))
        print()
    if "\r" in csv_text:
        raise SystemExit("FAIL: CR byte in the summary CSV")
    CSV_OUT.write_text(csv_text, encoding="utf-8", newline="\n")
    print("wrote %s" % CSV_OUT.name)


if __name__ == "__main__":
    main()
