#!/usr/bin/env python3
"""P429 reducer selftest: SYNTHETIC contract fixtures + negative controls.

Extracted verbatim from `p429_slot_tools.py` (same cases, same output lines)
so BOTH P429 code files stay <= 1000 lines. The reducer reaches this module
LAZILY from `run_selftest`; this module imports the reducer (p429_slot_tools)
and the landed P426 strict loader at module scope, so there is no top-level
cycle: p429_slot_tools imports p429_selftest only INSIDE run_selftest, and
the isolated interpreter (`python -B -I ... p429_slot_tools.py --selftest`)
works because every module inserts its own directory on sys.path.

NO measurements, NO binaries: every record here is a synthetic fixture built
to the judge diagnostic contract (p429_activation / p429_windows) and every
negative control asserts the PRECISE fail-closed reason.

Entry points:
  - `python -B -I docs/perf/p429/p429_slot_tools.py --selftest`  (preferred)
  - `python -B -I docs/perf/p429/p429_selftest.py [WORKDIR]`     (direct)
  - `import p429_selftest; p429_selftest.run_selftest(None)`     (library)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# The reducer dir itself (isolated mode -I does NOT put the script dir on
# sys.path) plus the P426/P427 support dirs it depends on.
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p426"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "p427"))

import p429_slot_tools as _tools  # noqa: E402
from p426_slot_tools import Fail, strict_json_loads  # noqa: E402

# Reducer/validator entry points under test (re-exported for SPY-free use).
reduce_clean = _tools.reduce_clean
diag_validate = _tools.diag_validate
windows_check = _tools.windows_check

# Contract constants asserted by the fixtures.
NON_APPLICABLE_LABELS = _tools.NON_APPLICABLE_LABELS
EXPECTED_REQUEST = _tools.EXPECTED_REQUEST
COUNTER_KEYS = _tools.COUNTER_KEYS
BASE_ARM = _tools.BASE_ARM
CLEAN_LABELS = _tools.CLEAN_LABELS
CLEAN_REPS = _tools.CLEAN_REPS
DIAG_REPS = _tools.DIAG_REPS
P429_ACTIVATION = _tools.P429_ACTIVATION
P429_WINDOWS = _tools.P429_WINDOWS
P381_FIELD = _tools.P381_FIELD
ACTIVATION_CEILING = _tools.ACTIVATION_CEILING

# --- Selftest fixtures and cases -------------------------------------------

SELFTEST_SCENARIO = "large_dense"


def _activation(label: str, scenario: str, **overrides) -> dict:
    """Build a contract-valid p429_activation for `label` (synthetic)."""
    if label in NON_APPLICABLE_LABELS:
        return {"applicable": False, "requested": None, "publication": None,
                "resolved": None, "config_conflicts_delta": None,
                P381_FIELD: None, "counters": None,
                "supported_kernel": None}
    pf, px = EXPECTED_REQUEST[label]
    req = {"prefault_fresh_large": pf, "prefer_used_large_prefix": px}
    counters = {k: 0 for k in COUNTER_KEYS}
    if pf:
        counters["prefault_eligible_calls"] = 7
        counters["prefault_kernel_accepted"] = 7
    if px:
        counters["prefix_hits"] = 50 if scenario == "large_dense" else 3
        counters["prefix_deviations"] = 5 if scenario == "large_dense" else 0
    # Independent P381 oracle: EQUAL to the P481 prefix_hits population on
    # the prefix-enabled label; an arbitrary (nonzero) baseline delta on
    # the other Sefer labels, which is type-checked only.
    indep = counters["prefix_hits"] if px else 12
    act = {"applicable": True, "requested": dict(req),
           "publication": dict(req), "resolved": dict(req),
           "config_conflicts_delta": 0, P381_FIELD: indep,
           "counters": counters, "supported_kernel": True}
    if "supported_kernel" in overrides:
        act["supported_kernel"] = overrides["supported_kernel"]
    if "requested" in overrides:
        act["requested"] = overrides["requested"]
    if "resolved" in overrides:
        act["resolved"] = overrides["resolved"]
    if "config_conflicts_delta" in overrides:
        act["config_conflicts_delta"] = overrides["config_conflicts_delta"]
    if "independent" in overrides:
        act[P381_FIELD] = overrides["independent"]
    if "counters" in overrides:
        act["counters"] = dict(act["counters"], **overrides["counters"])
    return act


def _windows(scenario: str, **overrides) -> dict:
    # `write` mirrors the judge: touch_pages stores ONE byte per touched
    # page, so count == bytes (never a synthetic 2048-byte volume).
    # alloc/free bytes are the SUMMED REQUESTED payload sizes and must be
    # equal because both scenarios free every allocation.
    write = ({"ns": 200, "count": 5, "bytes": 5}
             if scenario == "large_dense"
             else {"ns": 0, "count": 0, "bytes": 0})
    w = {"alloc": {"ns": 1000, "count": 10, "bytes": 4096},
         "write": write,
         "free": {"ns": 300, "count": 10, "bytes": 4096}}
    if "write" in overrides:
        w["write"] = overrides["write"]
    return w


def _diag_record(scenario: str, label: str, rep: int,
                 scenario_windows: str | None = None) -> dict:
    return {"scenario": scenario, "slot_arm": label, "arm": BASE_ARM[label],
            "rep": rep, "seed": 100 + rep, "scale": 1, "ops": 1000,
            "ns_per_op": 1000.0 + rep, "peak_rss": 200000000 + rep,
            "checksum": f"ck{rep:02d}", "user_ms": 1, "kernel_ms": 1,
            "faults": 10,
            P429_ACTIVATION: _activation(label, scenario),
            P429_WINDOWS: _windows(scenario_windows or scenario)}


def _clean_record(scenario: str, label: str, rep: int) -> dict:
    factor = {"sefer": 1.0, "sefer_off_control": 1.0, "sefer_prefault": 0.9,
              "sefer_prefer_prefix": 0.92, "mi": 1.0, "sys": 1.0}[label]
    return {"scenario": scenario, "slot_arm": label, "arm": BASE_ARM[label],
            "rep": rep, "seed": 100 + rep, "scale": 1,
            "ops": 1000, "ns_per_op": 1000.0 * factor * (1 + 0.001 * rep),
            "peak_rss": 200000000 + rep, "end_rss": 190000000,
            "checksum": f"ck{rep:02d}", "user_ms": 1, "kernel_ms": 1,
            "faults": 10}


def _write_fixture(outdir: str, scenario: str) -> None:
    """Materialize a SYNTHETIC contract-valid fixture tree (no binaries)."""
    os.makedirs(outdir, exist_ok=True)

    def dump(name: str, obj: dict) -> None:
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh)

    for fname, reps in (("clean_order.txt", CLEAN_REPS),
                        ("diag_order.txt", DIAG_REPS)):
        with open(os.path.join(outdir, fname), "w", encoding="utf-8",
                  newline="\n") as fh:
            for r in range(1, reps + 1):
                rot = [CLEAN_LABELS[(r - 1 + k) % len(CLEAN_LABELS)]
                       for k in range(len(CLEAN_LABELS))]
                fh.write(f"{r} " + " ".join(rot) + "\n")
    for rep in range(1, CLEAN_REPS + 1):
        for label in CLEAN_LABELS:
            dump(f"clean_{scenario}_{label}_rep{rep}.json",
                 _clean_record(scenario, label, rep))
    for rep in range(1, DIAG_REPS + 1):
        for label in CLEAN_LABELS:
            dump(f"diag_{scenario}_{label}_rep{rep}.json",
                 _diag_record(scenario, label, rep))


def _selftest_diag(outdir: str, scenario: str = SELFTEST_SCENARIO) -> dict:
    return diag_validate(outdir, scenario)


def _expect_fail(outdir: str, what: str, needle: str,
                 scenario: str = SELFTEST_SCENARIO) -> None:
    try:
        reduce_clean(outdir, scenario)
    except Fail as e:
        if needle not in str(e):
            raise Fail(f"selftest {what}: WRONG cause (want {needle!r}): "
                       f"{str(e)[:200]!r}") from None
        print(f"OK   selftest negative {what}: rejected: {str(e)[:120]}")
        return
    raise Fail(f"selftest {what}: NOT rejected (fail-closed broken)")


def _mutated(tmp: str, name: str, base: str, label: str, rep: int,
             scenario: str, mut) -> str:
    d = os.path.join(tmp, name)
    shutil.copytree(base, d)
    path = os.path.join(d, f"diag_{scenario}_{label}_rep{rep}.json")
    rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
    mut(rec)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return d


def _mutated_file(tmp: str, name: str, base: str, fname: str, mut) -> str:
    """Copy the fixture tree and mutate ONE named record file."""
    d = os.path.join(tmp, name)
    shutil.copytree(base, d)
    path = os.path.join(d, fname)
    rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
    mut(rec)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return d


def _mutated_clean_label(tmp: str, name: str, base: str, scenario: str,
                         label: str, mut) -> str:
    """Copy fixture tree and mutate that clean label across every rep."""
    d = os.path.join(tmp, name)
    shutil.copytree(base, d)
    for rep in range(1, CLEAN_REPS + 1):
        path = os.path.join(d, f"clean_{scenario}_{label}_rep{rep}.json")
        rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
        mut(rec)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
    return d


def _mutated_all(tmp: str, name: str, base: str, scenario: str, rep: int,
                 mut) -> str:
    """Copy the fixture tree and mutate the diagnostic record of `rep` for
    ALL SIX labels (so per-rep cross-label identity still AGREES)."""
    d = os.path.join(tmp, name)
    shutil.copytree(base, d)
    for label in CLEAN_LABELS:
        path = os.path.join(d, f"diag_{scenario}_{label}_rep{rep}.json")
        rec = strict_json_loads(open(path, encoding="utf-8").read(), path)
        mut(rec)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
    return d


def run_selftest(workdir: str | None) -> int:
    tmp = workdir or tempfile.mkdtemp(prefix="p429-selftest-")
    os.makedirs(tmp, exist_ok=True)
    base = os.path.join(tmp, "valid")
    _write_fixture(base, SELFTEST_SCENARIO)
    try:
        # 1. VALID INPUT: verdicts computed, nothing marked unavailable.
        summary = reduce_clean(base, SELFTEST_SCENARIO)
        if summary.get("usable_for_decision") is not True:
            raise Fail("selftest valid: usable_for_decision is not True")
        if summary.get("unusable_reasons") != []:
            raise Fail("selftest valid: unusable_reasons must be empty")
        pf = summary["families"]["sefer_prefault"]
        px = summary["families"]["sefer_prefer_prefix"]
        if pf["verdict_5pct"] != "win_5pct":
            raise Fail(f"selftest valid: prefault verdict "
                       f"{pf['verdict_5pct']!r} != 'win_5pct' (valid "
                       "input must allow verdict computation)")
        if px["verdict_5pct"] != "win_5pct":
            raise Fail(f"selftest valid: prefix verdict "
                       f"{px['verdict_5pct']!r} != 'win_5pct'")
        if summary["activation"]["sefer_prefault"]["prefault"] != "on_ok":
            raise Fail("selftest valid: prefault activation not on_ok")
        # The independent P381 oracle equals the P481 prefix_hits on the
        # prefix-enabled label (both scenarios), and is accepted as a
        # nonzero baseline delta on the other Sefer labels.
        for scen in ("large_dense", "large"):
            a = _tools.activation_check(
                _diag_record(scen, "sefer_prefer_prefix", 1),
                "sefer_prefer_prefix", scen, f"valid-px-{scen}")
            if a[P381_FIELD] != a["counters"]["prefix_hits"]:
                raise Fail(f"selftest valid {scen}: independent P381 delta "
                           f"{a[P381_FIELD]!r} != prefix_hits "
                           f"{a['counters']['prefix_hits']!r}")
            a = _tools.activation_check(
                _diag_record(scen, "sefer", 1), "sefer", scen,
                f"valid-sefer-{scen}")
            if a[P381_FIELD] != 12 or a["counters"]["prefix_hits"] != 0:
                raise Fail(f"selftest valid {scen}: prefix-OFF sefer must "
                           "accept a nonzero independent P381 baseline "
                           f"delta (got {a[P381_FIELD]!r})")
        print("OK   selftest valid input: independent P381 delta == P481 "
              "prefix_hits on the prefix-enabled label; nonzero baseline "
              "accepted on prefix-OFF sefer")
        # The ACTIVATION verdict is capped and NO activation GO exists,
        # while the wall-clock stats stay separately computed.
        actq = summary["activation_qualification"]
        if summary.get("activation_go") is not False:
            raise Fail("selftest valid: activation_go must be False")
        if summary.get("activation_go_blockers") != [_tools.POPULATE_BYTES_BLOCKER]:
            raise Fail("selftest valid: populate-byte limitation must be "
                       "explicitly scoped to activation_go")
        if actq["global"] != ACTIVATION_CEILING:
            raise Fail(f"selftest valid: activation ceiling "
                       f"{actq['global']!r} != {ACTIVATION_CEILING!r}")
        for lab in ("sefer_prefault", "sefer_prefer_prefix"):
            fam = summary["families"][lab]
            if fam["activation"]["verdict"] != ACTIVATION_CEILING:
                raise Fail(f"selftest valid: {lab} activation verdict above "
                           "the BLOCKING ceiling")
            if fam["activation"]["activation_go"] is not False:
                raise Fail(f"selftest valid: {lab} activation GO emitted")
            if fam["verdict_5pct"] != "win_5pct":
                raise Fail(f"selftest valid: {lab} wall-clock verdict lost")
        expected_blocker = (
            "байты populate не сверяются: нужен счётчик байтов в "
            "продукте или согласованное изменение критерия")
        if expected_blocker not in summary["blockers"]:
            raise Fail("selftest valid: exact populate-bytes blocker missing: "
                       f"{summary['blockers']!r}")
        if summary["usable_for_decision"] is not True:
            raise Fail("selftest valid: populate-bytes blocker must not make "
                       "wall-clock evidence unusable")
        oracle = _tools.reduce_diag(base, SELFTEST_SCENARIO)
        if (oracle.get("activation_go") is not False
                or expected_blocker not in oracle["blockers"]):
            raise Fail("selftest valid: oracle activation GO/exact blocker "
                       "wrong")
        print("OK   selftest valid input: activation verdict capped at the "
              "BLOCKING populate-bytes ceiling, no activation GO, blocker "
              "present; wall-clock stats separate")
        print("OK   selftest valid input: activation/windows accepted, "
              "verdicts computed (no invalidation)")
        # mi/sys N/A is accepted as nulls (never zero).
        d = _selftest_diag(base)
        mi = [r for r in d["records"] if r["slot_arm"] == "mi"][0]
        if mi["activation"]["applicable"] is not False:
            raise Fail("selftest valid: mi not N/A")
        print("OK   selftest valid input: mi/sys p429_activation N/A nulls")
        # 2. NO ACTIVATION (missing root object).
        d = _mutated(tmp, "no_activation", base, "sefer_prefault", 1,
                     SELFTEST_SCENARIO, lambda r: r.pop(P429_ACTIVATION))
        _expect_fail(d, "missing activation", "missing activation")
        # 2b. ELIGIBLE == 0 (present object, no calls).
        _mutated(tmp, "eligible_zero", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION]["counters"].update(
                     prefault_eligible_calls=0,
                     prefault_kernel_accepted=0))
        _expect_fail(os.path.join(tmp, "eligible_zero"),
                     "eligible==0", "eligible")
        # 3. REFUSALS > 0 on a supported kernel.
        _mutated(tmp, "refusals", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION]["counters"].update(
                     prefault_refusals=1))
        _expect_fail(os.path.join(tmp, "refusals"), "refusals>0 supported",
                     "refusal")
        # 4. REQUESTED/RESOLVED mismatch.
        _mutated(tmp, "resolved_mismatch", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION]["resolved"].update(
                     prefault_fresh_large=False))
        _expect_fail(os.path.join(tmp, "resolved_mismatch"),
                     "requested/resolved mismatch", "resolved")
        # 5. CONFLICT DELTA > 0.
        _mutated(tmp, "conflict", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update(
                     config_conflicts_delta=1))
        _expect_fail(os.path.join(tmp, "conflict"), "conflict delta>0",
                     "config_conflicts_delta")
        # 5b. REQUEST IDENTITY vs label.
        _mutated(tmp, "request_identity", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update(
                     requested={"prefault_fresh_large": False,
                                "prefer_used_large_prefix": False}))
        _expect_fail(os.path.join(tmp, "request_identity"),
                     "request identity", "request identity")
        # 5c. PUBLICATION != requested.
        _mutated(tmp, "publication_mismatch", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION]["publication"].update(
                     prefault_fresh_large=False))
        _expect_fail(os.path.join(tmp, "publication_mismatch"),
                     "publication mismatch", "publication")
        # 5d. EXTRA activation root key (exact key set).
        _mutated(tmp, "extra_key", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update(extra=1))
        _expect_fail(os.path.join(tmp, "extra_key"), "extra root key",
                     "exact key set")
        # 6. UNSUPPORTED KERNEL: classified UNKNOWN, NOT rejected/false win.
        d = _mutated(tmp, "unsupported", base, "sefer_prefault", 1,
                     SELFTEST_SCENARIO,
                     lambda r: r[P429_ACTIVATION].update(
                         supported_kernel=False))
        s = reduce_clean(d, SELFTEST_SCENARIO)
        fam = s["families"]["sefer_prefault"]
        if fam["verdict_5pct"] != "unknown" or "invalidation" not in fam:
            raise Fail("selftest unsupported kernel: prefault family not "
                       f"classified UNKNOWN with reason ({fam})")
        if (s["usable_for_decision"] is not False
                or not any("unsupported kernel" in reason
                           for reason in s["unusable_reasons"])):
            raise Fail("selftest unsupported kernel: decision usability not "
                       f"blocked with reason ({s['unusable_reasons']})")
        print("OK   selftest unsupported kernel: prefault family UNKNOWN "
              "with explicit reason (never a false win)")
        # 6b. CONTRADICTORY SUMMARY negative: invalid OFF control must never
        #      coexist with usable_for_decision:true or non-UNKNOWN verdicts.
        d = _mutated_clean_label(
            tmp, "off_invalid", base, SELFTEST_SCENARIO,
            "sefer_off_control",
            lambda r: r.update(ns_per_op=r["ns_per_op"] * 1.10))
        s = reduce_clean(d, SELFTEST_SCENARIO)
        if s["off_control"]["valid"] is not False:
            raise Fail("selftest contradictory summary: off_control.valid "
                       "must be False")
        if s["usable_for_decision"] is not False:
            raise Fail("selftest contradictory summary: OFF-invalid must "
                       "not pair with usable_for_decision=True")
        if not any("OFF control CI" in reason
                   for reason in s["unusable_reasons"]):
            raise Fail("selftest contradictory summary: OFF-invalid reason "
                       f"missing ({s['unusable_reasons']})")
        if any(f["verdict_5pct"] != "unknown"
               for f in s["families"].values()):
            raise Fail("selftest contradictory summary: OFF-invalid must not "
                       "pair with non-UNKNOWN verdicts")
        print("OK   selftest invalid OFF control: internally consistent "
              "UNKNOWN verdicts and unusable reason")
        # 7. ABSENT WINDOWS fail closed.
        _mutated(tmp, "no_windows", base, "mi", 1, SELFTEST_SCENARIO,
                 lambda r: r.pop(P429_WINDOWS))
        _expect_fail(os.path.join(tmp, "no_windows"),
                     "absent windows", "missing windows")
        # 8. `large` write phase must be exactly zero.
        large_rec = _diag_record("large", "sefer", 1)
        large_rec[P429_WINDOWS] = _windows(
            "large", write={"ns": 1, "count": 0, "bytes": 0})
        try:
            windows_check(large_rec, "large", "large-write")
        except Fail as e:
            if "write" not in str(e):
                raise Fail(f"selftest large write: wrong cause {e}") from None
            print(f"OK   selftest negative large write nonzero: rejected: "
                  f"{str(e)[:120]}")
        else:
            raise Fail("selftest large write nonzero was NOT rejected")
        # 9. mi/sys must use nulls, never zero.
        _mutated(tmp, "mi_zero", base, "mi", 1, SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update(
                     config_conflicts_delta=0))
        _expect_fail(os.path.join(tmp, "mi_zero"),
                     "mi N/A zero", "JSON null")
        # 10. WINDOW INVARIANT PAIRS (the judge dies on these).
        #     alloc.count == free.count
        _mutated(tmp, "alloc_count", base, "sefer", 1, SELFTEST_SCENARIO,
                 lambda r: r[P429_WINDOWS]["alloc"].update(count=11))
        _expect_fail(os.path.join(tmp, "alloc_count"),
                     "alloc.count != free.count", "alloc.count")
        #     alloc.bytes == free.bytes (summed REQUESTED payload sizes)
        _mutated(tmp, "free_bytes", base, "sefer", 1, SELFTEST_SCENARIO,
                 lambda r: r[P429_WINDOWS]["free"].update(bytes=0))
        _expect_fail(os.path.join(tmp, "free_bytes"),
                     "alloc.bytes != free.bytes", "alloc.bytes")
        #     dense write.bytes == write.count (one byte per touched page)
        _mutated(tmp, "write_bytes", base, "sefer", 1, SELFTEST_SCENARIO,
                 lambda r: r[P429_WINDOWS]["write"].update(bytes=2048))
        _expect_fail(os.path.join(tmp, "write_bytes"),
                     "dense write.bytes != write.count", "write.bytes")
        # The synthetic dense write fixture (IDENTICAL rule to the shell
        # emulator fixture) is ACCEPTED under write.count == write.bytes.
        w = windows_check(_diag_record(SELFTEST_SCENARIO, "sefer", 1),
                          SELFTEST_SCENARIO, "dense-write")
        if (w["write"]["count"] != 5
                or w["write"]["bytes"] != w["write"]["count"]):
            raise Fail("selftest dense-write fixture not accepted: "
                       f"{w['write']}")
        print("OK   selftest dense-write fixture accepted: write.count == "
              "write.bytes == 5 (alloc/free.bytes = summed requested sizes)")
        # 10a. IMPOSSIBLE ZERO windows are rejected (an all-zero window is
        #      impossible: both scenarios allocate AND free their objects,
        #      and large_dense always stores payload bytes).
        zero = {"ns": 0, "count": 0, "bytes": 0}
        _mutated(tmp, "windows_all_zero", base, "sefer", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r.update(
                     {P429_WINDOWS: {"alloc": dict(zero),
                                     "write": dict(zero),
                                     "free": dict(zero)}}))
        _expect_fail(os.path.join(tmp, "windows_all_zero"),
                     "all-zero dense windows", "must be > 0")
        # 10b. Same rule for the sparse control: the write phase stays
        #      EXACTLY zero but the alloc/free counts cannot be zero.
        rec_l = _diag_record("large", "sefer", 1)
        rec_l[P429_WINDOWS] = {"alloc": dict(zero), "write": dict(zero),
                               "free": dict(zero)}
        try:
            windows_check(rec_l, "large", "large-all-zero")
        except Fail as e:
            if "must be > 0" not in str(e):
                raise Fail(f"selftest large all-zero: wrong cause {e}") \
                    from None
            print(f"OK   selftest negative large all-zero windows: rejected: "
                  f"{str(e)[:120]}")
        else:
            raise Fail("selftest large all-zero windows was NOT rejected")
        # 10c. Permuted actual arms: both loaders reject each mi/sys label
        #      mismatch (label mi with sys arm and label sys with mi arm).
        #      Retain the Sefer diagnostic-arm negative from #437 as well.
        _mutated(tmp, "arm_permuted_sefer_diag", base, "sefer_prefault", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r.update(arm="sefer_prefer_prefix"))
        _expect_fail(os.path.join(tmp, "arm_permuted_sefer_diag"),
                     "permuted Sefer diagnostic arm", "arm mismatch")
        for series, loader in (("clean", "clean"), ("diag", "diag")):
            for label, wrong_arm in (("mi", "sys"), ("sys", "mi")):
                fname = f"{series}_{SELFTEST_SCENARIO}_{label}_rep1.json"
                case = f"{series}_arm_{label}_{wrong_arm}"
                if series == "clean":
                    d = _mutated_clean_label(
                        tmp, case, base, SELFTEST_SCENARIO, label,
                        lambda r, arm=wrong_arm: r.update(arm=arm))
                else:
                    d = _mutated_file(
                        tmp, case, base, fname,
                        lambda r, arm=wrong_arm: r.update(arm=arm))
                _expect_fail(d, f"{loader} {label} label with {wrong_arm} arm",
                             "arm mismatch")
        # 10d. The independent P381 oracle must equal the P481
        #      prefix_hits on the prefix-enabled label.
        _mutated(tmp, "p381_mismatch", base, "sefer_prefer_prefix", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update({P381_FIELD: 49}))
        _expect_fail(os.path.join(tmp, "p381_mismatch"),
                     "independent P381 delta != P481 prefix_hits",
                     P381_FIELD)
        # 10e. COUNTERFACTUAL: a mutated fixture whose independent oracle
        #      sees NO hit while the P481 population claims prefix_hits=50.
        #      The validator rejects it (the counterfactual is never data).
        _mutated(tmp, "counterfactual", base, "sefer_prefer_prefix", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].update({P381_FIELD: 0}))
        _expect_fail(os.path.join(tmp, "counterfactual"),
                     "counterfactual (mutated fixture) rejected",
                     "counterfactual")
        # 10f. The new field is part of the exact activation key set.
        _mutated(tmp, "no_independent", base, "sefer", 1,
                 SELFTEST_SCENARIO,
                 lambda r: r[P429_ACTIVATION].pop(P381_FIELD))
        _expect_fail(os.path.join(tmp, "no_independent"),
                     "missing independent P381 field", "exact key set")
        # 11. WORKLOAD IDENTITY per rep across labels (checksum/seed/scale,
        #     plus `ops` when reported).
        _mutated(tmp, "ident_checksum", base, "mi", 1, SELFTEST_SCENARIO,
                 lambda r: r.update(checksum="ckXX"))
        _expect_fail(os.path.join(tmp, "ident_checksum"),
                     "diag checksum mismatch across labels",
                     "workload identity mismatch")
        _mutated(tmp, "ident_seed", base, "sys", 1, SELFTEST_SCENARIO,
                 lambda r: r.update(seed=999))
        _expect_fail(os.path.join(tmp, "ident_seed"),
                     "diag seed mismatch across labels",
                     "workload identity mismatch")
        _mutated_file(tmp, "clean_ident_seed", base,
                      f"clean_{SELFTEST_SCENARIO}_mi_rep1.json",
                      lambda r: r.update(seed=999))
        _expect_fail(os.path.join(tmp, "clean_ident_seed"),
                     "clean seed mismatch across labels",
                     "workload identity mismatch")
        # 11b. Clean and diagnostic records of the SAME rep (equal seeds)
        #      must agree too; all six diag labels agree here, so only the
        #      cross-series comparison can reject.
        _mutated_all(tmp, "series_ident", base, SELFTEST_SCENARIO, 1,
                     lambda r: r.update(checksum="ckZZ"))
        _expect_fail(os.path.join(tmp, "series_ident"),
                     "clean/diag checksum mismatch",
                     "clean/diag workload identity mismatch")
        # 11c. Clean and diagnostic records of the SAME rep MUST share their
        #      seed: the slot passes BASE_SEED + rep to BOTH series, so a
        #      differing seed is a slot/workload identity defect and fails
        #      closed. Mutate ALL six diag labels of rep 1 (cross-label
        #      identity still AGREES), leaving only the cross-series seed
        #      comparison to reject.
        _mutated_all(tmp, "series_seed", base, SELFTEST_SCENARIO, 1,
                     lambda r: r.update(seed=999))
        _expect_fail(os.path.join(tmp, "series_seed"),
                     "clean/diag seed mismatch",
                     "clean/diag seed mismatch")
    except Fail as e:
        print(f"FAIL p429 selftest: {e}", file=sys.stderr)
        return 1
    print("P429 selftest PASS - SYNTHETIC contract fixtures only, no "
          "measurements, no binaries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_selftest(sys.argv[1] if len(sys.argv) > 1 else None))
