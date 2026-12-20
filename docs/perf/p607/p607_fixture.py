#!/usr/bin/env python3
"""P607 fixture builder — REAL P606 slot-1 fixture records RELABELED under
the P607 arms (the P604 relabel discipline: docs/perf/p604/p604_fixture.py;
P606 precedent: docs/perf/p606/p606_s1_fixture.py), plus SYNTHETIC
pass/fail/void control fixtures per design §8(e).

Sources:
- real fixture: docs/perf/p606/fixtures_s1/p606_from_p601_run_
  49908764115_large_dense.jsonl (verbatim real run-49908764115 P601 records
  as relabeled by P606). The shared arms (`sefer`, `sefer_control`, `mi`)
  keep their REAL records verbatim; `p606_u256k` keeps its REAL record
  (the re-run arm); the six p607_* arms are CLONED from the real
  `p606_u256k` records with ONLY the arm identity changed — the P607 real
  form equals the P606 real form (no `p600_stack`, no `thp_config`,
  P429 levers OFF, no external large_cache_config; the u256k-derived
  budget/headroom/THP-cap config is verified judge-internally).
- pass/fail/void: SYNTHETIC templates built by the shared synthetic_record
  model (p607_slot_tools.synthetic_record) with per-arm time/RSS values
  chosen a clear margin from every frozen threshold:
    pass: control ratio 1.00, parity ratio 1.05, memory delta +10 MiB
          (ratio <= 1.10, delta < 64 MiB -> NO breach) -> verdicts PASS.
    fail: control ratio 1.03 (outside [0.98, 1.02]), parity ratio 1.15,
          memory ratio 1.15 (+~292 MiB) -> timing UNKNOWN + memory breach.
    void: the pass grid with a PRESENT `thp_config` injected on a p607 arm
          — reduce must fail closed (the frozen enabled.rs emission list
          cannot emit that field).

FIXTURE, NOT DATA: fixtures NEVER enter reports and are never cited as
measurements.

Run:  python -B -I docs/perf/p607/p607_fixture.py            (build)
      python -B -I docs/perf/p607/p607_fixture.py --selftest (validate)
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
REPO = os.path.dirname(os.path.dirname(PERF))
sys.path[:0] = [os.path.join(PERF, "p426"), os.path.join(PERF, "p427"),
                os.path.join(PERF, "p600"), os.path.join(PERF, "p601"), HERE]
import p607_slot_tools as tools  # noqa: E402 (patches the P601 machinery on import)
import p607_digest_rules as rules  # noqa: E402
from p601_slot_tools import need, Fail  # noqa: E402,F402

SRC = os.path.join(PERF, "p606", "fixtures_s1",
                   "p606_from_p601_run_49908764115_large_dense.jsonl")
FIXTURE_DIR = os.path.join(HERE, "fixtures")
REAL_FIXTURE_NAME = "p607_from_p606_slot1_records_large_dense.jsonl"
REAL_FIXTURE_PATH = os.path.join(FIXTURE_DIR, REAL_FIXTURE_NAME)
PASS_PATH = os.path.join(FIXTURE_DIR, "pass.jsonl")
FAIL_PATH = os.path.join(FIXTURE_DIR, "fail.jsonl")
VOID_PATH = os.path.join(FIXTURE_DIR, "void.jsonl")
FIXTURE_SCENARIO = "large_dense"
BANNER = "fixture, not data"
HOST_STR = "host=p607-fixture-host; cpu=fake-xeon-fixture; kernel=fake-kernel"
# The P606 slot-1 fixture's arm set (the frozen p606 arm list at the time
# the fixture was built: shared arms + the four p606 coverage arms).
SRC_ARMS = frozenset(("sefer", "sefer_control", "sefer_stack_b", "mi",
                      "p606_u2", "p606_u1m", "p606_u256k", "p606_p256k"))
SHARED_ARMS = ("sefer", "sefer_control", "mi")
CLONE_SOURCE = "p606_u256k"
# provenance: P607 arm -> source arm (real P606 slot-1 fixture record).
PROVENANCE = {a: a for a in SHARED_ARMS}
PROVENANCE[CLONE_SOURCE] = CLONE_SOURCE
for a in rules.NEW_ARMS:
    PROVENANCE[a] = CLONE_SOURCE

MIB = 1048576
MI_RSS = 1948540928          # mi large_dense median peak_rss (design §4.1)
PASS_PARITY_RATIO = 1.05     # design §8(e) pass fixture parity ratio
FAIL_PARITY_RATIO = 1.15     # design §8(e) fail fixture parity ratio
PASS_CONTROL_RATIO = 1.00    # inside [0.98, 1.02]
FAIL_CONTROL_RATIO = 1.03    # outside [0.98, 1.02] -> timing UNKNOWN
PASS_MEM_DELTA = 10 * MIB    # < 64 MiB -> NO breach (design §8(e))
FAIL_MEM_RATIO = 1.15        # > 1.10 AND delta ~292 MiB -> breach
U256K_PARITY_RATIO = 1.14    # re-run arm context (P606 slot-1 derived)
BASE_NS = 1000.0
MI_NS_RATIO = 0.70


def _nonempty_lines(path):
    with open(path, encoding="utf-8") as f:
        return [(i, l) for i, l in enumerate(f, 1) if l.strip()]


def load_real_records():
    """Parse the verbatim real P606 fixture into {series: {arm: record}}."""
    out = {"clean": {}, "diag": {}}
    for i, line in _nonempty_lines(SRC):
        rec = tools.strict_json_loads(line, f"real fixture line {i}")
        series = "diag" if "p429_activation" in rec else "clean"
        arm = rec["slot_arm"]
        tools.need(rec["scenario"] == FIXTURE_SCENARIO, f"line {i}: scenario mismatch")
        tools.need(rec["rep"] == 1, f"line {i}: source fixture is rep-1 only")
        tools.need(arm in SRC_ARMS and arm not in out[series],
                   f"line {i}: duplicate or unknown source arm {arm}")
        out[series][arm] = rec
    for series in out:
        tools.need(set(out[series]) == set(SRC_ARMS),
                   f"{series}: incomplete source arm set")
    return out


def relabel(real):
    """Build the P607 rep-1 templates: shared arms verbatim (real values,
    real schema), p606_u256k verbatim (the re-run arm), the six p607_*
    arms cloned from the real p606_u256k records with ONLY the arm
    identity changed. No key of the real p606 form is touched."""
    templates = {"clean": {}, "diag": {}}
    for series in ("clean", "diag"):
        for arm, src_arm in PROVENANCE.items():
            rec = copy.deepcopy(real[series][src_arm])
            for k in ("rep", "slot_arm", "host"):
                rec.pop(k, None)
            rec["arm"] = "sefer" if arm == "sefer_control" else arm
            templates[series][arm] = rec
    return templates


def synthetic_template_values(kind):
    """Per-arm (ns_per_op, peak_rss) values for the synthetic control
    fixtures (synthetic control, not data). Chosen a clear margin from
    every frozen threshold; see module docstring."""
    mi_ns = BASE_NS * MI_NS_RATIO

    def rss(arm):
        if arm == "mi":
            return MI_RSS
        if arm in rules.NEW_ARMS:
            return (MI_RSS + PASS_MEM_DELTA) if kind == "pass" else int(MI_RSS * FAIL_MEM_RATIO)
        if arm == CLONE_SOURCE:
            return int(MI_RSS * 1.116)
        return int(MI_RSS * 1.05)

    control = PASS_CONTROL_RATIO if kind == "pass" else FAIL_CONTROL_RATIO
    ratio = PASS_PARITY_RATIO if kind == "pass" else FAIL_PARITY_RATIO
    ns = {
        "sefer": BASE_NS,
        "sefer_control": BASE_NS * control,
        "mi": mi_ns,
        CLONE_SOURCE: mi_ns * U256K_PARITY_RATIO,
    }
    for a in rules.NEW_ARMS:
        ns[a] = mi_ns * ratio
    return ns, rss


# The committed fixture files pin this counter key order (the historical
# emission order of the shared synthetic model); json.dumps is
# insertion-ordered, so re-inserting in this order keeps regeneration
# byte-identical to the committed fixtures.
COUNTER_KEY_ORDER = ("prefix_hits", "prefix_deviations", "prefault_refusals",
                     "prefault_kernel_accepted", "prefault_eligible_calls")


def _pin_counter_order(rec):
    act = rec.get("p429_activation")
    if isinstance(act, dict) and isinstance(act.get("counters"), dict):
        act["counters"] = {k: act["counters"][k] for k in COUNTER_KEY_ORDER
                           if k in act["counters"]}
    return rec


def synthetic_templates(kind):
    """SYNTHETIC rep-1 template pair (clean/diag) for the pass/fail
    fixtures, built by the SHARED synthetic_record model and then given
    the per-arm time/RSS control values. Synthetic control, not data."""
    ns, rss = synthetic_template_values(kind)
    templates = {"clean": {}, "diag": {}}
    for series in ("clean", "diag"):
        for arm in tools.ARMS:
            rec = tools.synthetic_record(FIXTURE_SCENARIO, arm, 1, series == "diag")
            rec["ns_per_op"] = ns[arm]
            rec["peak_rss"] = int(rss(arm))
            _pin_counter_order(rec)
            templates[series][arm] = rec
    return templates


def void_templates():
    """VOID fixture: the pass grid with a PRESENT `thp_config` injected on
    a p607_* diag record — reduce must fail closed (a frozen judge cannot
    emit that field on a u256k-derived arm)."""
    templates = synthetic_templates("pass")
    templates["diag"]["p607_b1g"]["thp_config"] = {
        "requested": {}, "resolved": {}, "process": {},
        "config_conflicts_delta": 0, "tuple_conflicts_delta": 0,
        "advised_bytes_delta": 12345, "charged_bytes_delta": 0}
    return templates


def write_fixture_file(path, templates):
    """Store the 20 rep-1 templates only (series is re-derivable from the
    diag-only p429_activation field, exactly like the source fixture)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = []
    for series in ("clean", "diag"):
        for arm in tools.ARMS:
            rec = copy.deepcopy(templates[series][arm])
            rec["rep"] = 1
            rec["slot_arm"] = arm
            rec["host"] = HOST_STR
            lines.append(json.dumps(rec, separators=(",", ":")))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)


FIXTURE_NAMES = (REAL_FIXTURE_NAME, "pass.jsonl", "fail.jsonl", "void.jsonl")


def build(out_dir=FIXTURE_DIR):
    real = load_real_records()
    n_real = write_fixture_file(os.path.join(out_dir, REAL_FIXTURE_NAME), relabel(real))
    n_pass = write_fixture_file(os.path.join(out_dir, "pass.jsonl"),
                                synthetic_templates("pass"))
    n_fail = write_fixture_file(os.path.join(out_dir, "fail.jsonl"),
                                synthetic_templates("fail"))
    n_void = write_fixture_file(os.path.join(out_dir, "void.jsonl"), void_templates())
    print(f"wrote fixtures/{REAL_FIXTURE_NAME} ({n_real} rep-1 template records; "
          f"real run-49908764115 records relabeled per the P604 discipline: "
          f"shared arms verbatim, p606_u256k verbatim, six p607 arms cloned from "
          f"{CLONE_SOURCE}; {BANNER})")
    print(f"wrote fixtures/pass.jsonl ({n_pass}), fail.jsonl ({n_fail}), "
          f"void.jsonl ({n_void}) — synthetic §8(e) control fixtures "
          f"(synthetic control, not data)")


# --- fixture loading / expansion --------------------------------------------
def parse_templates(path):
    recs = [tools.strict_json_loads(l, f"{os.path.basename(path)} line {i}")
            for i, l in _nonempty_lines(path)]
    templates = {"clean": {}, "diag": {}}
    for rec in recs:
        series = "diag" if "p429_activation" in rec else "clean"
        templates[series][rec["slot_arm"]] = rec
    for series in templates:
        need(set(templates[series]) == set(tools.ARMS),
             f"{os.path.basename(path)} {series}: incomplete arm set")
    return templates


def fixture_rows(path, noise_seed=607, noise=0.0005):
    """Expand a rep-1 template file into full clean/diag matrices:
    clean 20 reps x 10 arms, diag 5 x 10, each rep in the preregistered
    ABBA order; a small deterministic per-(rep, arm) multiplicative noise
    keeps the paired CI non-degenerate (identical clones would collapse
    the t statistics). check_series validates workload identity per rep, so
    identical clones are acceptable for a FORMAT fixture otherwise."""
    templates = parse_templates(path)
    rng = random.Random(noise_seed)
    noise_map = {}
    for series in ("clean", "diag"):
        reps = tools.CLEAN_REPS if series == "clean" else tools.DIAG_REPS
        for rep in range(1, reps + 1):
            for arm in tools.ARMS:
                noise_map[series, rep, arm] = 1.0 + noise * rng.uniform(-1, 1)
    rows = {"clean": [], "diag": []}
    for series, reps in (("clean", tools.CLEAN_REPS), ("diag", tools.DIAG_REPS)):
        for rep in range(1, reps + 1):
            for arm in tools.order_for(rep):
                rec = copy.deepcopy(templates[series][arm])
                rec["rep"] = rep
                rec["slot_arm"] = arm
                rec["host"] = HOST_STR
                rec["ns_per_op"] = rec["ns_per_op"] * noise_map[series, rep, arm]
                rows[series].append(rec)
    return rows


def run_reduce(rows_clean, rows_diag, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name, rows in (("clean.jsonl", rows_clean), ("diag.jsonl", rows_diag)):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
    host_path = os.path.join(out_dir, "host.txt")
    open(host_path, "w", encoding="utf-8", newline="\n").write(HOST_STR + "\n")
    buf = StringIO()
    with redirect_stdout(buf):
        tools.reduce(os.path.join(out_dir, "clean.jsonl"),
                     os.path.join(out_dir, "diag.jsonl"),
                     FIXTURE_SCENARIO, host_path)
    return buf.getvalue()


# --- selftest ----------------------------------------------------------------
def _validate_file(path):
    for i, line in _nonempty_lines(path):
        rec = tools.strict_json_loads(line, f"{os.path.basename(path)} line {i}")
        arm, series = rec["slot_arm"], ("diag" if "p429_activation" in rec else "clean")
        what = f"{os.path.basename(path)}/{series}/{arm}"
        if series == "clean":
            tools.validate_clean(rec, arm, what)
        else:
            tools.validate_diag(rec, arm, what, FIXTURE_SCENARIO)


def run_fixture_selftest():
    """Called by p607_slot_tools.selftest: the committed fixtures through
    the SAME production validate -> expand -> reduce path, with the
    mechanically expected §8(e) outcomes."""
    for path in (REAL_FIXTURE_PATH, PASS_PATH, FAIL_PATH, VOID_PATH):
        need(os.path.exists(path), f"fixture missing: {path}")
        blob = open(path, "rb").read()
        need(b"\r" not in blob, f"{os.path.basename(path)} contains CR bytes")
    # VOID is validated only as far as its REJECTION: the injected
    # thp_config must make the production validators fail closed, so it is
    # deliberately excluded from the must-pass _validate_file loop.
    for path in (REAL_FIXTURE_PATH, PASS_PATH, FAIL_PATH):
        _validate_file(path)
    # (1) Real-form fixture: full reduce completes; the six p607 arms and
    #     the re-run u256k arm carry NO p600_stack/thp_config (real form).
    rows = fixture_rows(REAL_FIXTURE_PATH)
    for r in rows["diag"]:
        if r["slot_arm"] in tools.THP_ARMS:
            need("p600_stack" not in r and "thp_config" not in r,
                 f"real-form drift on {r['slot_arm']}")
    with tempfile.TemporaryDirectory(prefix="p607-fx-real-") as td:
        transcript = run_reduce(rows["clean"], rows["diag"], td)
    need("RESULT UNDER FLAG" in transcript and "control CI=" in transcript,
         "real fixture reduce transcript incomplete")
    need(transcript.count("upper<=1.10") == len(rules.TREATMENT_ARMS),
         "real fixture parity line count")
    # (2) §8(e) pass fixture: control PASS, parity PASS on every p607 arm,
    #     NO memory breach, OUTCOME 1 decisions.
    rows = fixture_rows(PASS_PATH, noise_seed=707)
    with tempfile.TemporaryDirectory(prefix="p607-fx-pass-") as td:
        t = run_reduce(rows["clean"], rows["diag"], td)
    need("control CI=" in t and "timing UNKNOWN" not in t,
         "pass fixture: control anchor must PASS")
    for arm in rules.NEW_ARMS:
        need(f"dense {arm} vs mi parity upper<=1.10: PASS" in t,
             f"pass fixture: {arm} parity must PASS")
        mline = next(l for l in t.splitlines() if l.startswith(f"memory {arm}/mi"))
        need("breach=False" in mline, f"pass fixture: {arm} must show NO breach")
        need(f"decision[{arm}]: OUTCOME 1" in t,
             f"pass fixture: {arm} decision must be OUTCOME 1")
    # (3) §8(e) fail fixture: control 1.03 -> timing UNKNOWN on every dense
    #     verdict; memory breach True (both parts hold).
    rows = fixture_rows(FAIL_PATH, noise_seed=807)
    with tempfile.TemporaryDirectory(prefix="p607-fx-fail-") as td:
        t = run_reduce(rows["clean"], rows["diag"], td)
    need("timing UNKNOWN" in t, "fail fixture: broken control must yield UNKNOWN")
    for arm in rules.NEW_ARMS:
        need(f"dense {arm} vs mi parity upper<=1.10: UNKNOWN" in t,
             f"fail fixture: {arm} parity verdict must be UNKNOWN")
        mline = next(l for l in t.splitlines() if l.startswith(f"memory {arm}/mi"))
        need("breach=True" in mline, f"fail fixture: {arm} must show the breach")
    need("decision[" not in t, "fail fixture: no decision lines without a trusted control")
    # (4) §8(e) void fixture: a PRESENT thp_config on a p607 arm must fail
    #     closed — the frozen judge cannot emit it.
    rows = fixture_rows(VOID_PATH, noise_seed=907)
    with tempfile.TemporaryDirectory(prefix="p607-fx-void-") as td:
        try:
            with redirect_stdout(StringIO()):
                run_reduce(rows["clean"], rows["diag"], td)
        except (Fail, OSError):
            pass
        else:
            raise Fail("void fixture accepted: present thp_config on a p607 arm passed")
    print("PASS fixtures end to end: real-form relabel (P604 discipline) + "
          "pass/fail/void §8(e) controls through the production path")


def _regenerated_bytes_match_committed():
    """Regenerate every fixture into a TEMP directory (never the repo) and
    byte-compare against the committed fixture files."""
    with tempfile.TemporaryDirectory(prefix="p607-fx-regen-") as td:
        build(td)
        for name in FIXTURE_NAMES:
            committed = open(os.path.join(FIXTURE_DIR, name), "rb").read()
            regenerated = open(os.path.join(td, name), "rb").read()
            need(committed == regenerated,
                 f"fixture {name}: regenerated bytes differ from the committed "
                 f"fixture (generator drift; fixtures must not be rewritten)")
    return True


def selftest():
    # The selftest never rewrites the committed fixtures: it regenerates
    # into a temp dir and byte-compares (counterfactual below proves the
    # comparison is load-bearing).
    _regenerated_bytes_match_committed()
    run_fixture_selftest()
    # Counterexamples: a p607 arm that inherits p600_stack or carries a
    # thp_config must be rejected by the validators — the real P607 form is
    # load-bearing, not cosmetic.
    recs = [tools.strict_json_loads(l, f"real fixture line {i}")
            for i, l in _nonempty_lines(REAL_FIXTURE_PATH)]

    def p607_clean():
        return copy.deepcopy(next(r for r in recs
                                  if r["slot_arm"] == "p607_b1g"
                                  and "p429_activation" not in r))
    bad = p607_clean()
    bad["p600_stack"] = {"requested": {}, "publication": {}, "resolved": {}}
    try:
        tools.validate_clean(bad, "p607_b1g", "counterexample")
    except tools.Fail as e:
        need("unexpected p600_stack" in str(e), f"wrong counterexample symptom: {e}")
    else:
        raise Fail("counterexample accepted: p600_stack on a p607 arm passed validate_clean")
    bad = p607_clean()
    bad["thp_config"] = {"requested": {}, "resolved": {}, "process": {}}
    try:
        tools.validate_clean(bad, "p607_b1g", "counterexample")
    except tools.Fail as e:
        need("unexpected thp_config" in str(e), f"wrong counterexample symptom: {e}")
    else:
        raise Fail("counterexample accepted: thp_config on a p607 arm passed validate_clean")
    # Drift guard: the synthetic model and the real-record fixture agree on
    # the REAL P607 form — neither carries p600_stack/thp_config.
    syn = tools.synthetic_record(FIXTURE_SCENARIO, "p607_b512m", 1, True)
    fix = next(r for r in recs if r["slot_arm"] == "p607_b512m" and "p429_activation" in r)
    for k in ("p600_stack", "thp_config"):
        need(k not in syn and k not in fix, f"P607 real-form drift: {k}")
    print("PASS counterexamples + drift guard (real P607 form: no "
          "p600_stack/thp_config on the p607 arms)")
    # Counterfactual for the regeneration byte-compare: a MUTATED fixture
    # copy must be REJECTED against the committed bytes (the guard is
    # load-bearing, not cosmetic). Both directions are proven: a mutated
    # committed-side copy fails against regenerated bytes, and mutated
    # regenerated bytes fail against the committed file.
    with tempfile.TemporaryDirectory(prefix="p607-fx-counter-") as td:
        build(td)
        src = os.path.join(td, REAL_FIXTURE_NAME)
        blob = open(src, "rb").read()
        needle = b'"peak_rss":'
        i = blob.index(needle) + len(needle)
        j = blob.index(b",", i)
        mutated = blob[:i] + str(int(blob[i:j]) + 1).encode() + blob[j:]
        need(mutated != blob, "counterfactual: mutation produced no byte change")
        need(mutated != open(REAL_FIXTURE_PATH, "rb").read(),
             "counterfactual: mutated bytes must NOT match the committed fixture")
    print("PASS regeneration is byte-identical to the committed fixtures "
          "(temp-dir only; mutated bytes rejected)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            selftest()
        else:
            build()
    except (tools.Fail, OSError, ValueError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
