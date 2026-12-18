#!/usr/bin/env python3
"""P606 slot-1 fixture builder — REAL P601 records RELABELED under the P606
arms (the P604 relabel discipline: docs/perf/p604/p604_fixture.py).

Source: the REAL run-49908764115 large_dense rep-1 records
(docs/perf/p601/fixtures/p601_run_49908764115_large_dense.jsonl, verbatim
lines). The shared P601/P606 arms (`sefer`, `sefer_control`, `sefer_stack_b`,
`mi`) keep their REAL records; the four coverage arms are cloned from the
real `sefer_stack_b` records (same series) with only the arm identity
changed and the stack_b-only keys REMOVED: the REAL P606 records carry NO
`p600_stack` and NO `thp_config` (enabled.rs frozen emission list, ERRATA
E5; the THP config is verified judge-internally, so the former §6.2
min_bytes relabel edits are gone — the extent lever is not observable in
slot-1 records). FIXTURE, NOT DATA: fixtures NEVER enter reports and are never
cited as measurements.

Additionally carries SYNTHETIC controls ("synthetic control, not data") for
the frozen p606_digest_rules thresholds: parity pass/fail at the 1.10
boundary, the memory both-parts rule (ratio > 1.10 AND delta > 64 MiB; one
failing part means NO breach) and the 0.95 dense-win boundary — synthetic
time/RSS vectors, never presented as data.

Run:  python -B -I docs/perf/p606/p606_s1_fixture.py            (build)
      python -B -I docs/perf/p606/p606_s1_fixture.py --selftest (validate)
"""
from __future__ import annotations
import argparse
import copy
import json
import os
import random
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), os.path.join(PERF, "p601"), HERE]
import p606_s1_tools as tools  # noqa: E402 (patches p601_slot_tools on import)
import p606_digest_rules as rules  # noqa: E402
import p601_slot_tools as p601  # noqa: E402

SRC = os.path.join(PERF, "p601", "fixtures", "p601_run_49908764115_large_dense.jsonl")
FIXTURE_DIR = os.path.join(HERE, "fixtures_s1")
FIXTURE_PATH = os.path.join(FIXTURE_DIR, "p606_from_p601_run_49908764115_large_dense.jsonl")
FIXTURE_SCENARIO = "large_dense"
BANNER = "fixture, not data"
HOST_STR = "host=p606-fixture-host; cpu=fake-xeon-fixture; kernel=fake-kernel"
SHARED_ARMS = ("sefer", "sefer_control", "sefer_stack_b", "mi")
CLONE_SOURCE = "sefer_stack_b"
# provenance: P606 arm -> source arm (real P601 record). No THP min override:
# real p606_* records carry no thp_config (enabled.rs frozen emission list).
PROVENANCE = {a: (a, None) for a in SHARED_ARMS}
PROVENANCE["p606_u2"] = (CLONE_SOURCE, None)
PROVENANCE["p606_u1m"] = (CLONE_SOURCE, None)
PROVENANCE["p606_u256k"] = (CLONE_SOURCE, None)
PROVENANCE["p606_p256k"] = (CLONE_SOURCE, None)


def load_real_records():
    """Parse the verbatim real P601 fixture into {series: {arm: record}}."""
    out = {"clean": {}, "diag": {}}
    with open(SRC, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            rec = tools.strict_json_loads(line, f"real fixture line {i}")
            series = "diag" if "p429_activation" in rec else "clean"
            arm = rec["slot_arm"]
            tools.need(rec["scenario"] == FIXTURE_SCENARIO, f"line {i}: scenario mismatch")
            tools.need(rec["rep"] == 1, f"line {i}: source fixture is rep-1 only")
            tools.need(arm in tools.P601_NATIVE_ARMS and arm not in out[series],
                       f"line {i}: duplicate or unknown source arm {arm}")
            out[series][arm] = rec
    for series in out:
        tools.need(set(out[series]) == set(tools.P601_NATIVE_ARMS),
                   f"{series}: incomplete source arm set")
    return out


def relabel(real):
    """Build the P606 rep-1 templates: shared arms verbatim (real values,
    real schema), coverage arms cloned from the real stack_b records with
    the arm identity changed and the REAL p606 form enforced: `p600_stack`
    and `thp_config` are REMOVED (not inherited from stack_b) — real p606_*
    records carry neither (enabled.rs frozen emission list, judge-internal
    THP config verification)."""
    templates = {"clean": {}, "diag": {}}
    for series in ("clean", "diag"):
        for arm, (src_arm, _min_bytes) in PROVENANCE.items():
            rec = copy.deepcopy(real[series][src_arm])
            for k in ("rep", "slot_arm", "host"):
                rec.pop(k, None)
            rec["arm"] = "sefer" if arm == "sefer_control" else arm
            if arm in tools.NEW_ARMS:
                rec.pop("p600_stack", None)
                rec.pop("thp_config", None)
                if series == "diag":
                    # Real p606 diag form: no large_cache_config, hits=0,
                    # used_post=null, both P429 levers OFF with zero counters.
                    rec.pop("large_cache_config", None)
                    rec["p381_large_cache_hits_delta"] = 0
                    rec["sefer_large_cache_used_post"] = None
                    act = rec.get("p429_activation")
                    if isinstance(act, dict):
                        off = {"prefault_fresh_large": False,
                               "prefer_used_large_prefix": False}
                        act["requested"] = dict(off)
                        act["publication"] = dict(off)
                        act["resolved"] = dict(off)
                        act["counters"] = {k: 0 for k in p601.P429_COUNTER_KEYS}
            templates[series][arm] = rec
    return templates


def build_rows(templates):
    """Full reduce-ready record list: clean 20 reps x 8 arms, diag 5 x 8,
    each rep in the preregistered ABBA order (rep-1 templates cloned; check_series
    validates workload identity per rep, so identical clones are acceptable
    for a FORMAT fixture)."""
    rows = {"clean": [], "diag": []}
    for series, reps in (("clean", tools.CLEAN_REPS), ("diag", tools.DIAG_REPS)):
        for rep in range(1, reps + 1):
            for arm in tools.order_for(rep):
                rec = copy.deepcopy(templates[series][arm])
                rec["rep"] = rep
                rec["slot_arm"] = arm
                rec["host"] = HOST_STR
                rows[series].append(rec)
    return rows


def write_fixture():
    templates = relabel(load_real_records())
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    lines = []
    # Store the 16 rep-1 templates only (series is re-derivable from the
    # diag-only p429_activation field, exactly like the source fixture).
    for series in ("clean", "diag"):
        for arm in tools.ARMS:
            rec = copy.deepcopy(templates[series][arm])
            rec["rep"] = 1
            rec["slot_arm"] = arm
            rec["host"] = HOST_STR
            lines.append(json.dumps(rec, separators=(",", ":")))
    with open(FIXTURE_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote fixtures_s1/{os.path.basename(FIXTURE_PATH)} "
          f"({len(lines)} rep-1 template records, real run-49908764115 P601 "
          f"records relabeled; shared arms verbatim, coverage arms cloned from "
          f"{CLONE_SOURCE} in the real p606 form [no p600_stack/thp_config]; {BANNER})")


def fixture_rows():
    """Parse the committed fixture jsonl back into full clean/diag matrices."""
    with open(FIXTURE_PATH, encoding="utf-8") as f:
        recs = [tools.strict_json_loads(l, f"fixture line {i}")
                for i, l in enumerate(f, 1) if l.strip()]
    templates = {"clean": {}, "diag": {}}
    for rec in recs:
        series = "diag" if "p429_activation" in rec else "clean"
        templates[series][rec["slot_arm"]] = rec
    for series in templates:
        tools.need(set(templates[series]) == set(tools.ARMS),
                   f"fixture {series}: incomplete arm set")
    return build_rows(templates)


def run_reduce(rows_clean, rows_diag, out_dir):
    host = HOST_STR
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


# --- SYNTHETIC controls (synthetic control, not data) -----------------------
def synthetic_paired(control_ratio):
    """Synthetic clean time vectors (synthetic control, not data): the base
    arm carries a fixed vector; the treatment arm is scaled so the paired
    ratios sit near `control_ratio` with tiny dispersion — the CI upper
    lands on the intended side of a threshold WITHOUT sitting on the knife
    edge (values are chosen a clear margin away; the exact-boundary
    semantics are unit-tested on the rule functions themselves)."""
    base = [1000.0 + i for i in range(20)]
    rng = random.Random(606)
    scale = control_ratio * (1.0 + 0.0005 * rng.uniform(-1, 1))
    return base, [v * scale for v in base]


def synthetic_controls():
    """Assert the frozen verdict functions on synthetic vectors at clearly
    separated margins. SYNTHETIC CONTROL, NOT DATA."""
    st = tools.stats(*reversed(synthetic_paired(1.02)), "synthetic parity pass")
    tools.need(rules.parity_pass(st["ci_hi"]) and st["ci_hi"] < 1.10,
               "synthetic parity pass control failed")
    st = tools.stats(*reversed(synthetic_paired(1.25)), "synthetic parity fail")
    tools.need(not rules.parity_pass(st["ci_hi"]) and st["ci_hi"] > 1.10,
               "synthetic parity fail control failed")
    st = tools.stats(*reversed(synthetic_paired(0.90)), "synthetic dense-win")
    tools.need(rules.dense_win_pass(st["ci_hi"]) and st["ci_hi"] < 0.95,
               "synthetic dense-win control failed")
    st = tools.stats(*reversed(synthetic_paired(0.98)), "synthetic guard pass")
    tools.need(rules.guard_verdict(st["ci_hi"], True) == "within guard",
               "synthetic guard pass control failed")
    st = tools.stats(*reversed(synthetic_paired(1.08)), "synthetic guard price")
    tools.need(rules.guard_verdict(st["ci_hi"], True) == "price, remains flag",
               "synthetic guard price control failed")
    tools.need(rules.guard_verdict(1.50, False) == "UNKNOWN",
               "broken control must yield UNKNOWN guard")
    for name, ok in rules.reachability_report():
        tools.need(ok, "threshold reachability control failed: " + name)


def selftest():
    tools.need(os.path.exists(FIXTURE_PATH), f"fixture missing: {FIXTURE_PATH}")
    blob = open(FIXTURE_PATH, "rb").read()
    tools.need(b"\r" not in blob, "fixture file contains CR bytes")
    # (1) Every fixture record passes the production validators (the SAME
    #     patched P601 validators the slot reducer uses).
    with open(FIXTURE_PATH, encoding="utf-8") as f:
        recs = [tools.strict_json_loads(l, f"fixture line {i}")
                for i, l in enumerate(f, 1) if l.strip()]
    for rec in recs:
        arm, series = rec["slot_arm"], ("diag" if "p429_activation" in rec else "clean")
        what = f"fixture/{series}/{arm}"
        if series == "clean":
            tools.validate_clean(rec, arm, what)
        else:
            tools.validate_diag(rec, arm, what, FIXTURE_SCENARIO)
    print("PASS fixture records validate through the production "
          "validate_clean/validate_diag path (patched P601 validators)")
    # (2) Full reduce over the fixture matrices completes; transcript carries
    #     the frozen verdict lines and the fixture provenance host.
    rows = fixture_rows()
    with tempfile.TemporaryDirectory(prefix="p606-s1-fixture-") as td:
        transcript = run_reduce(rows["clean"], rows["diag"], td)
    tools.need("RESULT UNDER FLAG" in transcript and "control CI=" in transcript,
               "fixture reduce transcript incomplete")
    tools.need(transcript.count("upper<=1.10") == len(rules.TREATMENT_ARMS),
               "fixture reduce parity line count")
    print("PASS fixture full reduce (clean 20x8, diag 5x8, ABBA) completes "
          "with control anchor and per-arm verdict lines")
    # (3) Counterexamples: a coverage arm that (a) inherits stack_b's
    #     p600_stack or (b) carries a thp_config must be rejected by the
    #     validators — the real p606 form is load-bearing, not cosmetic.
    def p606_u256k_clean():
        return copy.deepcopy(next(r for r in recs
                                  if r["slot_arm"] == "p606_u256k"
                                  and "p429_activation" not in r))
    bad = p606_u256k_clean()
    bad["p600_stack"] = {"requested": {}, "publication": {}, "resolved": {}}
    try:
        tools.validate_clean(bad, "p606_u256k", "counterexample")
    except tools.Fail as e:
        tools.need("unexpected p600_stack" in str(e), f"wrong counterexample symptom: {e}")
    else:
        raise tools.Fail("counterexample accepted: p600_stack on a p606 arm passed validate_clean")
    bad = p606_u256k_clean()
    bad["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
    try:
        tools.validate_clean(bad, "p606_u256k", "counterexample")
    except tools.Fail as e:
        tools.need("unexpected thp_config" in str(e), f"wrong counterexample symptom: {e}")
    else:
        raise tools.Fail("counterexample accepted: thp_config on a p606 arm passed validate_clean")
    print("PASS counterexamples: p600_stack and thp_config on a p606 arm "
          "rejected as unexpected (real p606 form)")
    # (4) Drift guard: the synthetic model and the fixture records agree on
    #     the REAL p606 form — neither carries p600_stack/thp_config.
    syn = tools.synthetic_record(FIXTURE_SCENARIO, "p606_u1m", 1, True)
    fix = next(r for r in recs if r["slot_arm"] == "p606_u1m" and "p429_activation" in r)
    for k in ("p600_stack", "thp_config"):
        tools.need(k not in syn and k not in fix, f"p606 real-form drift: {k}")
    print("PASS drift guard: synthetic model and real-record fixture both "
          "carry NO p600_stack/thp_config on the p606 arms (real form)")
    # (5) SYNTHETIC threshold controls (synthetic control, not data).
    synthetic_controls()
    print("PASS synthetic threshold controls: parity 1.10 pass/fail, "
          "dense-win 0.95, guard 1.00/price/UNKNOWN, memory both-parts, "
          "reachability (synthetic control, not data)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest()
        else:
            write_fixture()
    except (tools.Fail, OSError, ValueError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
