#!/usr/bin/env python3
"""P614 large_dense residual gap readout from the archived P607 diagnostics.

Task #363 (card 162); analysis-only, no measurements, no runtime or default
change, `perf(runtime)` is not used. Reads ONLY the committed P607 archive
`docs/perf/p607/results/p607-large_dense.tar.gz` (verified per-member against
`docs/perf/p607/results/manifest.json`: archive bytes + sha256, exact member
list, per-member bytes + sha256), extracts it into a TEMP dir, and derives
the diagnostic readout of the `large_dense` job: which diagnostic fields
exist, the per-arm user/kernel/fault/memory splits (n=5 diagnostic repeats,
NO intervals -- medians/min/max only), and the component deltas of the
`p606_u256k` arm against `mi`. The FROZEN P607 tooling and rules
(`p607_slot_tools.py`, `p607_digest_rules.py`) are IMPORTED by path and
re-used, never copied; this script additionally cross-checks the archived
`reducer.txt` `mechanism[...]` lines: each `mechanism[<slot_arm>]` record
list must equal the `diag.jsonl` records of that slot arm exactly. Standard
library only; no cargo, no judge binary, no network. Run with
`python -B -I -X utf8`.

Modes:
  (default)   verify + extract the archive, print the GENERATED blocks and
              write the summary CSV
              docs/perf/P614_LARGE_DENSE_RESIDUAL_GAP_READOUT_summary.csv.
  --check     verify the archive AND that every GENERATED block embedded in
              docs/perf/P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md
              byte-matches this script's regeneration AND that the summary
              CSV on disk byte-matches regeneration. No files are written.
  --selftest  synthetic controls through the SAME pipeline, writing ONLY
              inside a temp dir; the real results/ directory is never
              touched. Median/min/max/delta math and the mechanism
              cross-check are exercised; a mutated mechanism line is
              rejected.

Fail-closed: any mismatch aborts nonzero. Nothing here fabricates a value.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import pathlib
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PERF = HERE.parent
REPO = PERF.parent.parent
RESULTS = PERF / "p607" / "results"
ARCHIVE = RESULTS / "p607-large_dense.tar.gz"
MANIFEST = RESULTS / "manifest.json"
REPORT = PERF / "P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md"
CSV_OUT = PERF / "P614_LARGE_DENSE_RESIDUAL_GAP_READOUT_summary.csv"
SCENARIO = "large_dense"

sys.path[:0] = [str(PERF / "p607")]
import p607_slot_tools  # noqa: E402,F401  (frozen machinery, imported by path)
import p607_digest_rules as rules  # noqa: E402  (frozen thresholds)

MARK = "P614-READOUT"
BLOCKS = ["identity", "inventory", "readout", "delta"]

# Arms in the P607 diag_order; the first four are the arms of the question.
ALL_ARMS = [
    "sefer", "sefer_control", "p606_u256k", "mi", "p607_b1g", "p607_b512m",
    "p607_b256m", "p607_h512m", "p607_thp_cap", "p607_b1g_cap",
]
PRIMARY_ARMS = ["sefer", "p606_u256k", "p607_b1g", "mi"]

# Field inventory: field -> producer file:line (judge diagnostic-record
# assembler). Presence is COMPUTED from the data; each cited source is
# verified to exist and to carry the field token in the file.
INVENTORY_SOURCES = [
("ns_per_op", "examples/g1_wild_judge/record_tail.rs"),
("ns_per_op_raw", "examples/g1_wild_judge/record_tail.rs"),
("peak_rss", "examples/g1_wild_judge/record_tail.rs"),
("end_rss", "examples/g1_wild_judge/record_tail.rs"),
("checksum", "examples/g1_wild_judge/record_tail.rs"),
("smaps_errors", "examples/g1_wild_judge/record_tail.rs"),
("sampling_ns", "examples/g1_wild_judge/record_tail.rs"),
("ops", "examples/g1_wild_judge/record_tail.rs"),
("scenario", "examples/g1_wild_judge/record_tail.rs"),
("arm", "examples/g1_wild_judge/record_tail.rs"),
("seed", "examples/g1_wild_judge/record_tail.rs"),
("scale", "examples/g1_wild_judge/record_tail.rs"),
("user_ms", "examples/g1_wild_judge/enabled.rs"),
("kernel_ms", "examples/g1_wild_judge/enabled.rs"),
("faults", "examples/g1_wild_judge/enabled.rs"),
("seg_reserved", "examples/g1_wild_judge/enabled.rs"),
("seg_released", "examples/g1_wild_judge/enabled.rs"),
("config_conflicts", "examples/g1_wild_judge/enabled.rs"),
("anon_huge_peak", "examples/g1_wild_judge/enabled.rs"),
("anon_huge_end", "examples/g1_wild_judge/enabled.rs"),
    ("thp_req", "examples/g1_wild_judge/thp_request.rs"),
    ("thp_res", "examples/g1_wild_judge/thp_request.rs"),
    ("thp_hinted", "examples/g1_wild_judge/thp_request.rs"),
    ("thp_advised_bytes_delta", "examples/g1_wild_judge/diag.rs"),
    ("pool_req", "examples/g1_wild_judge/thp_request.rs"),
    ("pool_res", "examples/g1_wild_judge/thp_request.rs"),
("p222_pool_req", "examples/g1_wild_judge/enabled.rs"),
("p222_pool_res", "examples/g1_wild_judge/enabled.rs"),
("p222_adaptive_ceiling_req", "examples/g1_wild_judge/enabled.rs"),
("p222_adaptive_ceiling_resolved", "examples/g1_wild_judge/enabled.rs"),
("p222_seg_reserved_delta", "examples/g1_wild_judge/enabled.rs"),
("p222_seg_released_delta", "examples/g1_wild_judge/enabled.rs"),
("p222_reuse_delta", "examples/g1_wild_judge/enabled.rs"),
("run_seg_reserved_delta", "examples/g1_wild_judge/diag.rs"),
("run_seg_released_delta", "examples/g1_wild_judge/diag.rs"),
("realloc_counters.realloc_calls", "examples/g1_wild_judge/realloc_diag.rs"),
("realloc_counters.realloc_wall_ns", "examples/g1_wild_judge/realloc_diag.rs"),
("slow_path_counters.slow_find_segment_calls", "examples/g1_wild_judge/slow_path_diag.rs"),
    ("large_cache_config.effective_budget_bytes", "examples/g1_wild_judge/diag.rs"),
    ("large_cache_config.resolved_headroom_bytes", "examples/g1_wild_judge/diag.rs"),
    ("compact_prefix.effective_compact", "examples/g1_wild_judge/compact_prefix_diag.rs"),
    ("compact_prefix.thp.after_segments", "examples/g1_wild_judge/compact_prefix_diag.rs"),
    ("p429_activation.applicable", "examples/g1_wild_judge/p429_diag.rs"),
    ("p429_windows.alloc", "examples/g1_wild_judge/p429_diag.rs"),
    ("p381_large_cache_hits_delta", "examples/g1_wild_judge/diag.rs"),
    ("small_payload_decommit_wrapper_attempts_delta", "examples/g1_wild_judge/diag.rs"),
("binary_mode", "examples/g1_wild_judge/enabled.rs"),
("tier1_hits", "examples/g1_wild_judge/enabled.rs"),
("refill_events", "examples/g1_wild_judge/enabled.rs"),
("slot_arm", "docs/perf/p607/p607_slot_tools.py"),
]
# Fields the question asked about that the P607 form does NOT carry.
ABSENT_FIELDS = [
    "P481 dense-handle counters (prefault_fresh_large attempts/activations/"
    "refusals, prefer_used_large_prefix hits) -- the P607 large_dense judge "
    "build has no large-dense-levers prefault oracle",
    "per-phase (fill / replacement / teardown) time or fault split",
    "madvise / munmap / decommit call counts (only seg_reserved/seg_released "
    "and the p222 deltas are recorded)",
    "raw per-repeat timestamps or intervals (n=5 medians only: no CI)",
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def verify_archive() -> dict:
    """Verify archive + members against the manifest; return the scenario
    manifest entry. Fail closed."""
    if not ARCHIVE.is_file() or not MANIFEST.is_file():
        raise SystemExit(f"FAIL: missing {ARCHIVE} or {MANIFEST}")
    man = read_manifest()
    entry = man["scenarios"][SCENARIO]
    raw = ARCHIVE.read_bytes()
    if len(raw) != entry["archive_bytes"]:
        raise SystemExit("FAIL: archive byte size mismatch")
    if sha256_bytes(raw) != entry["archive_sha256"]:
        raise SystemExit("FAIL: archive sha256 mismatch")
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        names = tf.getnames()
        if sorted(names) != sorted(entry["members"].keys()):
            raise SystemExit("FAIL: archive member list mismatch")
        for n, meta in entry["members"].items():
            data = tf.extractfile(n).read()
            if len(data) != meta["bytes"] or sha256_bytes(data) != meta["sha256"]:
                raise SystemExit(f"FAIL: member mismatch {n}")
    return entry


def extract(raw: bytes, dest: pathlib.Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        tf.extractall(dest)


def load_diag(diag_jsonl: str) -> dict:
    """Group large_dense diagnostic records by slot_arm."""
    arms: dict = {}
    for line in diag_jsonl.splitlines():
        if not line.strip():
            pass
        else:
            r = json.loads(line)
            if r.get("scenario") == SCENARIO:
                arms.setdefault(r["slot_arm"], []).append(r)
    return arms


def parse_mechanism(reducer_txt: str) -> dict:
    """Parse the reducer's mechanism[<slot_arm>] record lists."""
    mech = {}
    for line in reducer_txt.splitlines():
        if line.startswith("mechanism[") and "]: " in line:
            arm = line[len("mechanism["):line.index("]: ")]
            val = json.loads(line.split("]: ", 1)[1])
            if isinstance(val, list):
                mech[arm] = val
    return mech


def get(r: dict, path: str):
    cur = r
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def triple(recs: list, field: str):
    vals = [get(r, field) for r in recs]
    if any(v is None for v in vals):
        return None
    m = statistics.median(vals)
    return f"{m:g} [{min(vals):g}..{max(vals):g}]"


def field_present(recs: list, field: str) -> bool:
    return all(get(r, field) is not None for r in recs)


def verify_inventory_sources() -> None:
    for field, rel in INVENTORY_SOURCES:
        token = field.split(".")[-1]
        p = REPO / rel
        if not p.is_file():
            raise SystemExit(f"FAIL: inventory source missing {rel}")
        if token not in p.read_text(encoding="utf-8"):
            raise SystemExit(f"FAIL: token {token} not in {rel}")


def _median(recs, field):
    vals = [get(r, field) for r in recs]
    return statistics.median(vals)


def render_identity(entry: dict) -> str:
    man = read_manifest()
    L = ["| item | value |", "|---|---|",
         f"| CI run id | {man['run_id']} |",
         f"| slot / carrier | {man['slot']} / {man['carrier']} |",
         f"| archive | `docs/perf/p607/results/{ARCHIVE.name}` |",
         f"| archive sha256 | `{entry['archive_sha256']}` |",
         f"| archive bytes / members | {entry['archive_bytes']} / {entry['member_count']} |",
         f"| host_cpu (job) | {entry['host_cpu']} |",
         f"| clean / diag repeats | {man['clean_repeats']} / {man['diag_repeats']} |"]
    return "\n".join(L)


def render_inventory(arms: dict) -> str:
    every = [r for rs in arms.values() for r in rs]
    L = ["Field presence over ALL " + SCENARIO + " diagnostic records "
         "(present = the field is non-null in every record of every arm):", "",
         "| field | present | source (producer) |", "|---|---|---|"]
    for field, rel in INVENTORY_SOURCES:
        present = field_present(every, field)
        L.append(f"| `{field}` | {'YES' if present else 'NO'} | `{rel}` |")
    L.append("")
    L.append("Absent from the P607 diagnostic form (question asked, data does not have):")
    for a in ABSENT_FIELDS:
        L.append(f"- {a}")
    return "\n".join(L)


def render_readout(arms: dict) -> str:
    L = ["Per-arm diagnostic readout, n = diagnostic repeats (NO intervals: "
         "median [min..max]; ms fields are 10 ms `times`-quantized; memory "
         "columns are medians in MiB = bytes / 1048576). Diagnostic records "
         "are NOT timing evidence; the clean timing series is the P607 "
         "report's (CI run " + read_manifest()['run_id'] + ").", "",
         "| arm | n | user_ms | kernel_ms | ns_per_op | faults | peak_rss MiB | anon_huge_peak MiB | seg_res | seg_rel |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for arm in ALL_ARMS:
        recs = arms.get(arm)
        if not recs:
            pass
        else:
            rss = _median(recs, "peak_rss") / rules.MIB
            anon = _median(recs, "anon_huge_peak") / rules.MIB
            sr = _median(recs, "seg_reserved")
            sl = _median(recs, "seg_released")
            L.append(
                f"| `{arm}` | {len(recs)} | {triple(recs, 'user_ms')} | "
                f"{triple(recs, 'kernel_ms')} | {triple(recs, 'ns_per_op')} | "
                f"{triple(recs, 'faults')} | {rss:.3f} | {anon:.3f} | {sr:g} | {sl:g} |")
    return "\n".join(L)


def render_delta(arms: dict, mech: dict) -> str:
    a, b = arms["p606_u256k"], arms["mi"]
    ops = _median(a, "ops")
    d_user = _median(a, "user_ms") - _median(b, "user_ms")
    d_ker = _median(a, "kernel_ms") - _median(b, "kernel_ms")
    d_ns = _median(a, "ns_per_op") - _median(b, "ns_per_op")
    d_wall = d_ns * ops / 1e6
    d_faults = _median(a, "faults") - _median(b, "faults")
    d_rss = _median(a, "peak_rss") - _median(b, "peak_rss")
    rss_ratio = _median(a, "peak_rss") / _median(b, "peak_rss")
    share = d_ker / d_wall if d_wall else float("nan")
    per_fault = d_ker * 1000 / d_faults if d_faults else float("nan")
    L = ["Component deltas, `p606_u256k` minus `mi`, medians over the same "
         "n=5 diagnostic repeats (numerator/denominator named inline; "
         "DERIVED FROM DIAGNOSTIC REPEATS, not timing evidence):", "",
         "| component | delta (u256k - mi) | share of the wall residual |",
         "|---|---|---|",
         f"| wall residual (ns_per_op median delta {d_ns:g} x ops median {ops:g}) | {d_wall:.3f} ms | 100% (denominator) |",
         f"| kernel_ms median delta | {d_ker:g} ms | {share * 100:.1f}% (numerator = kernel_ms median delta, denominator = the wall residual above) |",
         f"| user_ms median delta (10 ms quantized) | {d_user:g} ms | {(d_wall - d_ker) / d_wall * 100:.1f}% implied remainder within quantization |",
         f"| faults median delta | {d_faults:g} faults | per-fault kernel cost ~= {per_fault:.1f} us/fault (numerator = kernel_ms median delta, denominator = faults median delta) |",
         f"| peak_rss median delta | {d_rss / rules.MIB:.3f} MiB (ratio {rss_ratio:.6f}; frozen memory rule: ratio > {rules.MEM_RATIO_MAX} AND delta > {rules.MEM_DELTA_MAX_BYTES / rules.MIB:.0f} MiB -> violation) | - |",
         "",
         f"Base context, `sefer` minus `mi` medians: kernel_ms "
         f"{_median(arms['sefer'], 'kernel_ms') - _median(b, 'kernel_ms'):g} ms, "
         f"faults {_median(arms['sefer'], 'faults') - _median(b, 'faults'):g}, "
         f"ns_per_op {_median(arms['sefer'], 'ns_per_op') - _median(b, 'ns_per_op'):g} "
         "-- the un-cached base pays a kernel delta orders of magnitude larger "
         "than the cached u256k residual.",
         "",
         "Cross-check: `mechanism[<slot_arm>]` records in the archived "
         f"`reducer.txt` equal the `diag.jsonl` records exactly for all "
         f"{len(mech)} slot arms carrying mechanism lines (verified before "
         "this block is printed)."]
    return "\n".join(L)


def check_mechanism(arms: dict, mech: dict) -> None:
    for arm, mrecs in mech.items():
        if arm not in arms:
            raise SystemExit(f"FAIL: mechanism arm {arm} not in diag.jsonl")
        if mrecs != arms[arm]:
            raise SystemExit(f"FAIL: mechanism[{arm}] != diag.jsonl records")


def write_csv(arms: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["scenario", "slot_arm", "n", "user_ms_med_min_max",
                "kernel_ms_med_min_max", "ns_per_op_med_min_max",
                "faults_med_min_max", "peak_rss_bytes_med",
                "anon_huge_peak_bytes_med", "seg_reserved_med",
                "seg_released_med"])
    for arm in ALL_ARMS:
        recs = arms.get(arm)
        if recs:
            w.writerow([SCENARIO, arm, len(recs),
                        triple(recs, "user_ms"), triple(recs, "kernel_ms"),
                        triple(recs, "ns_per_op"), triple(recs, "faults"),
                        _median(recs, "peak_rss"), _median(recs, "anon_huge_peak"),
                        _median(recs, "seg_reserved"), _median(recs, "seg_released")])
    return buf.getvalue()


def entry_diag_n(arm: str) -> int:
    return read_manifest()["diag_repeats"]


def load_all(entry: dict):
    raw = ARCHIVE.read_bytes()
    with tempfile.TemporaryDirectory() as td:
        dest = pathlib.Path(td)
        extract(raw, dest)
        diag = (dest / "diag.jsonl").read_text(encoding="utf-8")
        reducer = (dest / "reducer.txt").read_text(encoding="utf-8")
        arms = load_diag(diag)
        mech = parse_mechanism(reducer)
        check_mechanism(arms, mech)
        missing = [a for a in ALL_ARMS if a not in arms]
        if missing:
            raise SystemExit(f"FAIL: arms absent from diag.jsonl: {missing}")
        for arm, recs in arms.items():
            if len(recs) != entry_diag_n(arm):
                raise SystemExit(f"FAIL: unexpected diag repeat count for {arm}: {len(recs)}")
        blocks = {"identity": render_identity(entry),
                  "inventory": render_inventory(arms),
                  "readout": render_readout(arms),
                  "delta": render_delta(arms, mech)}
        csv_text = write_csv(arms)
        return blocks, csv_text


def block_text(name: str, body: str) -> str:
    return (f"<!-- GENERATED:{MARK}:{name} BEGIN -->\n{body}\n"
            f"<!-- GENERATED:{MARK}:{name} END -->")


def splice(doc: str, blocks: dict) -> str:
    for name in BLOCKS:
        begin = f"<!-- GENERATED:{MARK}:{name} BEGIN -->"
        end = f"<!-- GENERATED:{MARK}:{name} END -->"
        i = doc.find(begin)
        j = doc.find(end)
        if i < 0 or j < 0 or j < i:
            raise SystemExit(f"FAIL: doc missing markers for {name}")
        doc = doc[:i] + block_text(name, blocks[name]) + doc[j + len(end):]
    return doc


def selftest() -> None:
    base = {"scenario": SCENARIO, "seed": 1, "scale": 1, "ops": 100,
            "peak_rss": 1000, "end_rss": 500, "checksum": 1, "smaps_errors": 0,
            "sampling_ns": 1, "ns_per_op_raw": 1.0, "config_conflicts": 0,
            "anon_huge_peak": 800, "anon_huge_end": 400, "thp_req": None,
            "thp_res": None, "thp_hinted": 0, "pool_req": 0, "pool_res": 0,
            "seg_reserved": 10, "seg_released": 5, "arm": "", "rep": 0,
            "host": "t", "binary_mode": "x", "p222_pool_req": 0,
            "p222_pool_res": 0, "run_seg_reserved_delta": 0,
            "run_seg_released_delta": 0, "thp_advised_bytes_delta": 0,
            "p381_large_cache_hits_delta": 0,
            "small_payload_decommit_wrapper_attempts_delta": 0,
            "realloc_counters": {"realloc_calls": 0},
            "slow_path_counters": {"slow_find_segment_calls": 0}}
    recs = []
    for arm, ker, ns in (("mi", 80, 1000), ("p606_u256k", 90, 2000)):
        for rep in range(5):
            r = dict(base)
            r.update(slot_arm=arm, rep=rep, user_ms=60, kernel_ms=ker,
                     ns_per_op=ns + rep, faults=100 + rep)
            recs.append(r)
    arms = load_diag("\n".join(json.dumps(r) for r in recs))
    mech = {"mi": arms["mi"], "p606_u256k": arms["p606_u256k"]}
    check_mechanism(arms, mech)
    a, b = arms["p606_u256k"], arms["mi"]
    assert _median(a, "kernel_ms") - _median(b, "kernel_ms") == 10
    assert _median(a, "ns_per_op") - _median(b, "ns_per_op") == 1000
    assert _median(a, "faults") - _median(b, "faults") == 0
    assert triple(a, "kernel_ms") == "90 [90..90]"
    mutated = dict(arms["mi"][0])
    mutated["faults"] = mutated["faults"] + 1
    bad = {"mi": [mutated, *arms["mi"][1:]], "p606_u256k": arms["p606_u256k"]}
    try:
        check_mechanism(arms, bad)
        raise AssertionError("selftest mutation not detected")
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
    verify_inventory_sources()
    entry = verify_archive()
    blocks, csv_text = load_all(entry)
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
    CSV_OUT.write_text(csv_text, encoding="utf-8", newline="\n")
    print(f"wrote {CSV_OUT.name}")


if __name__ == "__main__":
    main()
