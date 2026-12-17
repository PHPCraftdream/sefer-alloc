#!/usr/bin/env python3
"""P603 fixture builder: relabeled REAL P404 records (task #488).

Builds `fixtures/p603_from_p404_large_dense.jsonl` by reading the REAL
records in `docs/perf/p404/results/raw.jsonl` AT GENERATION TIME (so the
record shape is real, never invented) and relabeling them under the P603
arms (design SS7.2): sefer, sefer_thp2, sefer_thp2_cache2g,
sefer_thp2_cache2g_prefix, sefer_stack_b, mi — 5 diagnostic reps per arm
(30 records). The P404 slot has 3 arms (b/sefer, cache2g/sefer_cache2g,
mi) x 10 reps, so P404 record SHAPES (and values) are REUSED across P603
arms: the fixtures are SYNTHETIC RELABELED DATA, i.e. FIXTURE, NOT DATA.
Fixtures NEVER enter reports; they exist so the digest's parsers and
oracles are exercised through their real production code path on the real
P404 field shape (P601 lesson: never fit the parser to an invented shape).

Relabeling changes EXACTLY THREE fields per record: `arm` (P603 arm),
`label` (p603_<arm>_rep<rep>, matching the slot's launch label) and
`rep` (1..5). Every other field —
including tail_phase_minflt, tail_census, tail_rollup, tail_host_thp — is
byte-value-identical to its P404 source record.

Provenance map (p404 raw.jsonl -> p603 fixture), per rep r in 1..5:
  sefer                    <- (rep r,     label b)
  sefer_thp2               <- (rep r + 5, label b)
  sefer_thp2_cache2g       <- (rep r,     label cache2g)
  sefer_thp2_cache2g_prefix<- (rep r + 5, label cache2g)
  sefer_stack_b            <- (rep r,     label cache2g)   [shape reuse, allowed]
  mi                       <- (rep r,     label mi)

Run:  python -B -I -X utf8 docs/perf/p603/p603_fixture.py            (build)
      python -B -I -X utf8 docs/perf/p603/p603_fixture.py --selftest (validate)
"""
from __future__ import annotations
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p603_results_digest as digest  # noqa: E402  (same-directory import)

P404_RAW = os.path.join(os.path.dirname(HERE),
                        "p404", "results", "raw.jsonl")
FIXTURE_PATH = os.path.join(HERE, "fixtures", "p603_from_p404_large_dense.jsonl")
RELABELED_FIELDS = ("arm", "label", "rep")
ARMS = digest.ARMS
REPS = digest.DIAG_REPS
# P603 arm -> function(rep) -> (p404 rep, p404 label)
PROVENANCE = {
    "sefer": lambda r: (r, "b"),
    "sefer_thp2": lambda r: (r + 5, "b"),
    "sefer_thp2_cache2g": lambda r: (r, "cache2g"),
    "sefer_thp2_cache2g_prefix": lambda r: (r + 5, "cache2g"),
    "sefer_stack_b": lambda r: (r, "cache2g"),
    "mi": lambda r: (r, "mi"),
}


def load_p404():
    """The real P404 records, keyed by (rep, label); validated count 30."""
    with open(P404_RAW, encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    if len(recs) != 30:
        raise SystemExit(f"p404 raw.jsonl: expected 30 real records, got {len(recs)}")
    by = {}
    for r in recs:
        by[(r["rep"], r["label"])] = r
    for rep in range(1, 11):
        for lb in ("b", "cache2g", "mi"):
            if (rep, lb) not in by:
                raise SystemExit(f"p404 raw.jsonl: missing record (rep {rep}, {lb})")
    return by


def build_rows(p404):
    """Relabeled fixture rows; only arm/label/rep change, order preserved."""
    rows = []
    for rep in range(1, REPS + 1):
        for arm in ARMS:
            src_rep, src_label = PROVENANCE[arm](rep)
            src = p404[(src_rep, src_label)]
            row = dict(src)  # shallow copy is safe: only top-level scalars change
            row["arm"] = arm
            row["label"] = f"p603_{arm}_rep{rep}"
            row["rep"] = rep
            rows.append(row)
    return rows


def rows_to_text(rows):
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)


def write_fixture():
    os.makedirs(os.path.dirname(FIXTURE_PATH), exist_ok=True)
    text = rows_to_text(build_rows(load_p404()))
    with open(FIXTURE_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(FIXTURE_PATH, HERE)} "
          f"({len(text.splitlines())} fixture records, relabeled fields: "
          f"{', '.join(RELABELED_FIELDS)}; fixture, NOT data)")


def selftest():
    """(1) the committed fixture file is byte-identical to a fresh rebuild
    from the real P404 raw.jsonl; (2) every fixture record passes the
    digest's PRODUCTION validator (same code path as CI archive data);
    (3) provenance: each fixture record equals its P404 source record on
    EVERY field except the three relabeled ones; (4) the digest's full
    compute path runs on the fixtures."""
    p404 = load_p404()
    fresh = rows_to_text(build_rows(p404))
    with open(FIXTURE_PATH, encoding="utf-8", newline="") as f:
        committed = f.read()
    if committed != fresh:
        raise SystemExit("committed fixture differs from a fresh rebuild from "
                         f"{os.path.relpath(P404_RAW, HERE)}; re-run without --selftest")
    print("PASS committed fixture byte-identical to fresh relabel of the real "
          "p404 raw.jsonl (30 records)")
    rows = [json.loads(l) for l in committed.splitlines() if l.strip()]
    by = digest.validate_records(rows, "fixture")  # production validator
    print("PASS all 30 fixture records pass the digest's production "
          "validate_records (real P404 record shape, 6 arms x 5 reps)")
    for rep in range(1, REPS + 1):
        for arm in ARMS:
            src_rep, src_label = PROVENANCE[arm](rep)
            src = p404[(src_rep, src_label)]
            row = by[(rep, arm)]
            for k in set(src) | set(row):
                if k in RELABELED_FIELDS:
                    continue
                if json.dumps(src.get(k), sort_keys=True) != json.dumps(row.get(k), sort_keys=True):
                    raise SystemExit(f"fixture {arm} rep{rep}: field {k} differs from "
                                     f"p404 source (rep {src_rep}, {src_label})")
    print("PASS provenance: every fixture record equals its p404 source record on "
          "all fields except " + ", ".join(RELABELED_FIELDS))
    res = digest.compute(by)
    sec = digest.render(res, "fixture selftest source")
    text = digest.render_all(sec)
    if "fixture" not in text:
        raise SystemExit("fixture provenance banner missing from rendered sections")
    print(f"PASS digest compute runs on fixtures (host_mode={res['host_mode']}, "
          f"d5_all_reps_ok={res['all_gap_ok']})")
    print("P603 fixture selftest: PASS (fixture, NOT data; fixtures never enter reports)")


def main():
    ap = argparse.ArgumentParser(description="P603 fixture builder (stdlib-only)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
    else:
        write_fixture()


if __name__ == "__main__":
    main()
