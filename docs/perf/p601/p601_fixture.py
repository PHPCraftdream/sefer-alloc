#!/usr/bin/env python3
"""Real-run fixture module for P601 (run 49908764115, large_dense).

The P601 slot tooling was synthetic-record-only when the first real CI run
(49908764115) failed the reducer with `missing thp_config`: the judge of that
run dropped the `thp_config` object from the two new P601 THP arms in every
scenario, and neither the selftest nor the shell emulator could see it because
both build their records from the same `synthetic_record` model. This module
makes the real rep-1 records first-class fixtures
(`fixtures/p601_run_49908764115_large_dense.jsonl`, verbatim lines) and turns
the CI failure into a counterexample: the unfixed fixture matrix must be
rejected by the unchanged reducer, the matrix with the reconstructed (fixed
judge FORMAT) `thp_config` must pass it.

Reconstructed `thp_config` objects are FORMAT proofs of the fixed judge only —
NOT mechanism evidence for run 49908764115's affected arms: the true P601
advised/charged deltas were never captured (except the diag advised delta via
the root `thp_advised_bytes_delta` field).
"""
from __future__ import annotations
import copy
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), REPO]
import p601_slot_tools as tools  # noqa: E402

FIXTURE_SCENARIO = "large_dense"
# The two arms whose `thp_config` was dropped by the run-49908764115 judge
# (judge bug, fixed in Rust separately) and whose THP deltas must be
# reconstructed for the fixed-format proof.
RECONSTRUCTED_THP_ARMS = ("sefer_thp2_cache2g", "sefer_thp2_cache2g_prefix")
FIXTURE_PATH = os.path.join(HERE, "fixtures", "p601_run_49908764115_large_dense.jsonl")
_CACHE = None


def real_fixture_records():
    """Parse the verbatim real-run fixture into {"clean": {arm: rec}, "diag": {arm: rec}}.

    Series is derived per record (diag iff `p429_activation` present) and the
    derivation is asserted consistent: each arm exactly once per series, both
    series complete over ARMS, scenario == FIXTURE_SCENARIO. Every record NOT
    in RECONSTRUCTED_THP_ARMS must pass the reducer's own validators as
    captured — the fixture's other arms match the contract exactly as the CI
    run produced them (only the two affected arms diverge)."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    out = {"clean": {}, "diag": {}}
    with open(FIXTURE_PATH, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            rec = tools.strict_json_loads(line, f"fixture line {i}")
            series = "diag" if "p429_activation" in rec else "clean"
            arm = rec["slot_arm"]
            need = tools.need
            need(rec["scenario"] == FIXTURE_SCENARIO, f"fixture line {i}: scenario mismatch")
            need(rec["rep"] == 1, f"fixture line {i}: fixture is rep-1 only")
            need(arm in tools.ARMS and arm not in out[series],
                 f"fixture line {i}: duplicate or unknown arm {arm}")
            out[series][arm] = rec
    for series, reps in (("clean", tools.CLEAN_REPS), ("diag", tools.DIAG_REPS)):
        tools.need(set(out[series]) == set(tools.ARMS),
                   f"fixture {series}: incomplete arm set; missing={sorted(set(tools.ARMS) - set(out[series]))}")
    for series in ("clean", "diag"):
        for arm, rec in out[series].items():
            if arm in RECONSTRUCTED_THP_ARMS:
                continue
            what = f"fixture/{series}/{arm}"
            if series == "clean":
                tools.validate_clean(rec, arm, what)
            else:
                tools.validate_diag(rec, arm, what, FIXTURE_SCENARIO)
    _CACHE = out
    return out


def reconstructed_thp_config(series, rec):
    """`thp_config` as the FIXED judge emits it for the two P601 THP arms.

    FORMAT proof only, NOT mechanism evidence for run 49908764115's affected
    arms: the object is an exact deep copy of the real same-series
    `sefer_thp2` record's `thp_config` (thp.rs publishes the SAME requested
    tuple for all THP arms) with conflicts zeroed and the run-specific deltas
    substituted — for diag the P601 record's own real root
    `thp_advised_bytes_delta` (validate_diag's oracle requires equality; this
    is the only truly captured delta), for clean the real `sefer_thp2` clean
    value; `charged_bytes_delta` always from the same-series real
    `sefer_thp2` record. The true P601 advised/charged deltas of the affected
    arms were never captured (except diag advised via the root field), so
    these records stay non-mechanism until re-shot (owner decides)."""
    recs = real_fixture_records()
    src = recs[series]["sefer_thp2"]["thp_config"]
    cfg = copy.deepcopy(src)
    cfg["config_conflicts_delta"] = 0
    cfg["tuple_conflicts_delta"] = 0
    cfg["advised_bytes_delta"] = (rec["thp_advised_bytes_delta"] if series == "diag"
                                  else src["advised_bytes_delta"])
    cfg["charged_bytes_delta"] = src["charged_bytes_delta"]
    return cfg


def fixture_matrix(fixed):
    """Full reduce-ready matrices cloned from the real rep-1 records with only
    `rec["rep"]` varied: clean 20 reps x 8 arms, diag 5 x 8, each rep in the
    preregistered ABBA order. check_series validates workload identity per
    rep, so identical clones are acceptable for a FORMAT test. When `fixed`
    is True the reconstructed `thp_config` is attached for
    RECONSTRUCTED_THP_ARMS (what the fixed judge would emit); when False the
    records stay exactly as run 49908764115 produced them (thp_config
    missing) and the reducer must reject them."""
    recs = real_fixture_records()
    out = {}
    for series, reps in (("clean", tools.CLEAN_REPS), ("diag", tools.DIAG_REPS)):
        rows = []
        for rep in range(1, reps + 1):
            for arm in tools.order_for(rep):
                rec = copy.deepcopy(recs[series][arm])
                rec["rep"] = rep
                if fixed and arm in RECONSTRUCTED_THP_ARMS:
                    rec["thp_config"] = reconstructed_thp_config(series, recs[series][arm])
                rows.append(rec)
        out[series] = rows
    return out["clean"], out["diag"]


def run_reduce(rows_clean, rows_diag, out_dir):
    """Materialize clean.jsonl/diag.jsonl/host.txt under `out_dir` (host is the
    fixture sefer clean record's real `host` field) and run tools.reduce with
    stdout captured. tools.Fail propagates unchanged."""
    host = real_fixture_records()["clean"]["sefer"]["host"]
    os.makedirs(out_dir, exist_ok=True)
    for name, rows in (("clean.jsonl", rows_clean), ("diag.jsonl", rows_diag)):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    host_path = os.path.join(out_dir, "host.txt")
    open(host_path, "w", encoding="utf-8", newline="\n").write(host + "\n")
    buf = StringIO()
    with redirect_stdout(buf):
        tools.reduce(os.path.join(out_dir, "clean.jsonl"), os.path.join(out_dir, "diag.jsonl"),
                     FIXTURE_SCENARIO, host_path)
    return buf.getvalue()


def selftest():
    """Fixture-driven regression for the run-49908764115 divergence:
    (a) counterexample — the unfixed real records must be rejected by the
    unchanged reducer with `missing thp_config` (the exact CI symptom);
    (b) the reconstructed fixed-judge FORMAT must pass the full reduce;
    (c) drift guard — synthetic_record's thp_config must still match the real
    captured thp_config of the arms that have one (format keys only; the
    advised/charged deltas are run-specific and must NOT be compared)."""
    need = tools.need
    # (a) Counterexample: reproduces CI run 49908764115's reducer failure.
    with tempfile.TemporaryDirectory(prefix="p601-fixture-counterexample-") as td:
        try:
            run_reduce(*fixture_matrix(False), td)
        except tools.Fail as e:
            need("missing thp_config" in str(e), f"counterexample must fail on thp_config, got: {e}")
        else:
            raise tools.Fail("counterexample accepted: unfixed fixture matrix passed reduce")
    # (b) Fixed FORMAT: reconstructed thp_config -> full reduce completes.
    with tempfile.TemporaryDirectory(prefix="p601-fixture-fixed-") as td:
        transcript = run_reduce(*fixture_matrix(True), td)
    need("RESULT UNDER FLAG" in transcript and "control CI=" in transcript,
         "fixed fixture reduce transcript missing RESULT UNDER FLAG / control CI")
    # (c) Drift guard: synthetic model vs real captured thp_config (format keys).
    recs = real_fixture_records()
    for arm in ("sefer_thp2", "sefer_stack_b"):
        for diag in (False, True):
            series = "diag" if diag else "clean"
            syn = tools.synthetic_record(FIXTURE_SCENARIO, arm, 1, diag)
            real = recs[series][arm]["thp_config"]
            for k in ("requested", "resolved", "process", "config_conflicts_delta",
                      "tuple_conflicts_delta"):
                need(syn["thp_config"][k] == real[k],
                     f"synthetic vs fixture thp_config drift: {arm}/{series}/{k}")
    print(f"P601 fixture selftest: PASS ({os.path.relpath(FIXTURE_PATH, REPO)}; counterexample: "
          f"unfixed run-49908764115 records rejected with 'missing thp_config'; "
          f"reconstructed fixed-judge FORMAT passes reduce; synthetic/real thp_config drift guard)")


if __name__ == "__main__":
    selftest()
