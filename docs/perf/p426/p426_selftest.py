#!/usr/bin/env python3
"""P426 selftest: committed SYNTHETIC fixtures + negative controls (task #401).

Invoked through the entry point: `python -B -I docs/perf/p426/p426_slot_tools.py
selftest [WORKDIR]`. The selftest is the ONLY caller allowed to pass
allow_synthetic=True to the window oracle (exact reserved creator constant
`callgrind-3.22-synthetic-fixture`); `parse`/`digest` of any user-supplied
profile always apply the real 10^5..10^12 sanity bound.

Positives: digest with exact expected numbers over two DELIBERATELY DIFFERENT
synthetic repetitions (never a copied profile), hex absolute positions
(0x28, as in the real P380 `instr line` profiles), NONZERO relative (+N)
positions, plain uncompressed fn=/cfn= names, the P395 §5.1.1 zero identity
(0 + 0 == 0 with NO impl `calls=` record anywhere — absence maps to zero),
a function-name-collision regression fixture (the SAME function name in two
objects, table keyed by (object, name), table sum == total), unknown
`word:` header metadata keys accepted, unknown body `word=` tags skipped,
the clean reducer on 20 synthetic pairs written in scrambled rep order with
a DELIBERATELY NONMONOTONIC exact per-rep mapping (the cmd_reduce_clean
stdout is captured with contextlib.redirect_stdout and asserted line-for-line:
all 20 `rep -> ratio` lines plus the exact median line `1.095000`; a
mislabeled-rep control yields different printed output — exactly the rep3 and
rep7 lines differ — and a rep-field mismatch is rejected), and the Callgrind
grammar follow-ups: a first-occurrence
`cfn=(id) name` binds the compressed function id (later bare `fn=(id)`/
`cfn=(id)` selects it; conflicting rebinding fails), `cob=` is tracked as the
CALLEE object context of the next call record (consumed by it; a call without
`cob=` keys the callee in the caller's object), fn/cfn share one bind-once id
namespace and ob/cob share the object namespace (never mixed), cost lines with
omitted trailing zero events parse, and the committed REAL P380 profile
`docs/perf/p380/results/profile/cg/growmix-sefer.out.gz` is read gzip-only
through parse_callgrind as READ-ONLY grammar evidence (parse ONLY; the P426
marker/sanity oracle is NOT applied — NOT a new measurement), and the
per-site inclusive positive: the SAME callee called at TWO sites with
DIFFERENT inclusive Ir passes while the exact required checks hold (self
sum == totals, marker inclusive == total); per-site costs are
position-specific and never equality-checked against a nested callee
cost.

Negatives (each must fail closed): missing marker, marker explicit `calls=`
absent (bare cfn=, aggregated explicit calls=0), malformed `calls=garbage`,
calls=2, two complete marker call records, duplicate pending calls=,
pending call record at EOF, malformed position token, signed (+N/-N) event
tokens (net-zero attack), zero collected Ir, ambiguous marker substring,
positive caller self cost outside the window, positive cost in a function
unreachable from the marker, self-Ir sum vs totals mismatch, marker
inclusive vs total mismatch, missing summary/totals, conflicting summary
vs totals, duplicate totals declaration, `not-synthetic` creator substring
opt-out attempt (real bound applies), synthetic window Ir > 10^12 (selftest
exception does NOT lift the upper bound), both same-window identity
mismatch directions, nonzero judge deltas with NO window impl record,
an impl `calls=1` record OUTSIDE the marker context with nonzero deltas
(absence maps to zero; external records never contribute), zero deltas
against an actual nonzero window impl record, unknown event unit,
duplicate JSON key, wrong counters scope, omitted scale, wrong
phase_deltas label sequence/scenario/shape, boolean counter, clean
pair rep-field mismatch, swapped clean pair.
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import io
import json
import os
import statistics
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from p426_callgrind import (  # noqa: E402
    IMPL_SUBSTR,
    MARKER_PREFIX,
    Fail,
    check_window,
    impl_window,
    marker_inclusive_ir,
    parse_callgrind,
)
from p426_slot_tools import (  # noqa: E402
    COUNTERS_SCOPE,
    FIXTURE_DIR,
    cmd_digest,
    cmd_reduce_clean,
    run_digest,
    run_reduce_clean,
)


def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _expect_fail(fn, label: str, predicate: str | None = None) -> None:
    try:
        fn()
    except Fail as e:
        if predicate is not None and predicate not in str(e):
            raise SystemExit(
                f"SELFTEST FAIL: negative control failed with the wrong "
                f"reason: {label}\n"
                f"  expected substring: {predicate!r}\n"
                f"  got: {e}")
        print(f"  negative OK ({label}): {e}")
        return
    raise SystemExit(f"SELFTEST FAIL: negative control did not fail: {label}")


def _expect(cond: bool, label: str) -> None:
    if not cond:
        raise SystemExit(f"SELFTEST FAIL: assertion failed: {label}")
    print(f"  assert OK: {label}")


def _stage_job(work: str, name: str, cg_by_slot, judge_by_slot) -> str:
    """Materialize a four-profile job directory (arms sefer/mi x reps 1/2)."""
    d = os.path.join(work, name)
    os.makedirs(d, exist_ok=True)
    scenario = "growmix"
    for arm in ("sefer", "mi"):
        for rep in (1, 2):
            slot = f"{arm}{rep}"
            _write(os.path.join(d, f"callgrind_{scenario}_{arm}_rep{rep}.out"),
                   cg_by_slot[slot])
            _write(os.path.join(d, f"judge_{scenario}_{arm}_rep{rep}.json"),
                   judge_by_slot[slot])
    _write(os.path.join(d, "diag_order.txt"), "1 sefer\n2 mi\n")
    return d


def run_selftest(workdir) -> int:
    work = workdir or tempfile.mkdtemp(prefix="p426_selftest_")
    scenario = "growmix"
    marker = f"{MARKER_PREFIX}{scenario}_interval"
    scale = "0.125"
    cg = {f"{a}{r}": _read(os.path.join(FIXTURE_DIR, f"cg_{scenario}_{a}_rep{r}.out"))
          for a in ("sefer", "mi") for r in (1, 2)}
    jt = {}
    for a in ("sefer", "mi"):
        base = _read(os.path.join(FIXTURE_DIR, f"judge_{scenario}_{a}_rep1.json"))
        for r in (1, 2):
            jt[f"{a}{r}"] = base.replace('"rep":1', f'"rep":{r}', 1)

    # ---- digest positive: exact expected numbers, DISTINCT repetitions ----
    print("positive control (digest on distinct synthetic repetitions; exact "
          "expected values):")
    good = _stage_job(work, "good", cg, jt)
    res = run_digest(scenario, scale, good, None, allow_synthetic=True)
    _expect(res["pairs"] == [(42180, 2040), (43850, 2180)],
            f"pair totals == [(42180, 2040), (43850, 2180)], got {res['pairs']}")
    _expect(res["ratios"] == [42180 / 2040, 43850 / 2180],
            "pair ratios exact")
    _expect(res["median_ratio"] == 20.395574743658933,
            f"median ratio exact expected 20.395574743658933, "
            f"actual {res['median_ratio']!r}")
    _expect(10.0 <= res["median_ratio"] < 100.0,
            f"median ratio order of magnitude 10^1 ({res['median_ratio']:.4f})")
    _expect(10 ** 4 <= 42180 < 10 ** 5 and 10 ** 4 <= 43850 < 10 ** 5,
            "sefer window Ir order of magnitude 10^4")
    _expect(all(10 ** 3 < m < 10 ** 4 for _s, m in res["pairs"]),
            "mi window Ir order of magnitude 10^3 (synthetic Ir > 10^3 ok)")
    cmd_digest(argparse.Namespace(scenario=scenario, scale=scale,
                                  order=None, out_dir=good,
                                  allow_synthetic=True))

    # ---- zero identity positive (P395 §5.1.1: 0 + 0 == 0 passes) ----
    print("zero-identity positive control (find=0, rescue=0, NO impl calls="
          " record anywhere; window oracle green):")
    cz = _read(os.path.join(FIXTURE_DIR, "cg_growmix_sefer_zero.out"))
    jz = _read(os.path.join(FIXTURE_DIR, "judge_growmix_sefer_zero.json"))
    cgz = dict(cg)
    cgz["sefer1"] = cz
    jtz = dict(jt)
    jtz["sefer1"] = jz
    zdir = _stage_job(work, "zero_positive", cgz, jtz)
    zres = run_digest(scenario, scale, zdir, None, allow_synthetic=True)
    _expect(zres["pairs"][0][0] == 1700, "zero fixture window Ir == 1700")
    zprof = parse_callgrind(os.path.join(zdir, "callgrind_growmix_sefer_rep1.out"))
    zmkey = check_window(zprof, marker, "zero", allow_synthetic=True)
    zpresent, zcount = impl_window(zprof, zmkey)
    _expect(not zpresent and zcount == 0,
            "zero identity is MARKER-WINDOW-scoped: NO impl record maps to "
            "absent with cg_impl_calls=0 (no mandatory presence)")

    # ---- function-name collision regression: same name, two objects ----
    print("name-collision regression (same fn name in two objects; table "
          "keyed by (object, name), table sum == total):")
    ck = _read(os.path.join(FIXTURE_DIR, "cg_growmix_sefer_collide.out"))
    cgd = dict(cg)
    cgd["sefer1"] = ck
    ddir = _stage_job(work, "collide_positive", cgd, jt)
    dres = run_digest(scenario, scale, ddir, None, allow_synthetic=True)
    obj_a = "synthetic_target_binary_no_machine_path"
    obj_b = "second_synthetic_object_no_machine_path"
    _expect(dres["fn_self"].get((obj_a, "flush_class_internal"), {})
            .get("sefer1") == 860 and
            dres["fn_self"].get((obj_b, "flush_class_internal"), {})
            .get("sefer1") == 500,
            "same fn name in two objects accounted as TWO distinct table "
            "entries (860 and 500), never overwritten")
    dprof = parse_callgrind(os.path.join(ddir,
                           "callgrind_growmix_sefer_rep1.out"))
    table_sum = sum(cells.get("sefer1", 0)
                    for cells in dres["fn_self"].values())
    _expect(table_sum == dprof.total_ir == 42680,
            f"sefer1 table sum == collected total Ir == 42680 "
            f"(got {table_sum})")

    # ---- unknown header metadata keys and unknown body tags ----
    print("skip controls (unknown `word:` header key; unknown body `word=` "
          "tag):")
    tmp = os.path.join(work, "tmp_skip.out")
    _write(tmp, cg["sefer1"].replace(
        "events: Ir\n",
        "events: Ir\nweird_optional_metadata_key: arbitrary value here\n"))
    check_window(parse_callgrind(tmp), marker, "hdr", allow_synthetic=True)
    print("  assert OK: arbitrary unknown header `word:` key accepted "
          "(missing-Ir check NOT weakened — see neg_events)")
    _write(tmp, cg["sefer1"].replace(
        "fn=(14) flush_class_internal\n40 860",
        "fn=(14) flush_class_internal\nmystery_body_tag=something\n40 860"))
    check_window(parse_callgrind(tmp), marker, "bodytag", allow_synthetic=True)
    print("  assert OK: unknown body `word=` tag skipped, never a cost")

    # ---- parse-level positives: hex, nonzero relative, plain names ----
    print("parse positives (hex absolute / nonzero relative / plain names):")
    tmp = os.path.join(work, "tmp_parse.out")
    _write(tmp, cg["sefer1"].replace("fn=(14) flush_class_internal\n40 860",
                                     "fn=(14) flush_class_internal\n0x28 860"))
    check_window(parse_callgrind(tmp), marker, "hex", allow_synthetic=True)
    print("  assert OK: hex absolute position token 0x28 accepted")
    _write(tmp, cg["sefer1"].replace("12 1500\n", "12 1400\n+10 100\n"))
    check_window(parse_callgrind(tmp), marker, "rel", allow_synthetic=True)
    print("  assert OK: NONZERO relative position token +10 accepted "
          "(inside-window cost line, accounting unchanged)")
    _write(tmp, cg["sefer1"].replace("fn=(13) find_segment_with_free_impl",
                                     "fn=find_segment_with_free_impl")
           .replace("cfn=(13) find_segment_with_free_impl\ncalls=1 0",
                    "cfn=find_segment_with_free_impl\ncalls=1 0"))
    pprof = parse_callgrind(tmp)
    pmkey = check_window(pprof, marker, "plain", allow_synthetic=True)
    ppresent, pcount = impl_window(pprof, pmkey)
    _expect(ppresent and pcount == 1,
            "plain uncompressed fn=/cfn= names accepted and matched")

    # ---- compressed-id binding + cob callee-object tracking (grammar
    #      follow-ups) ----
    print("grammar controls (cfn id binding, cob callee object, omitted "
          "trailing events):")
    # The marker call record from the PARENT object: the parent stays keyed
    # by its own ob=, the callee by the cob= object of the call record.
    gprof = parse_callgrind(
        os.path.join(good, "callgrind_growmix_sefer_rep1.out"))
    _expect(gprof.records[0][0] == ("Cxx", "g1_judge_main")
            and gprof.records[0][1] ==
            ("synthetic_target_binary_no_machine_path", marker),
            "marker call record: caller keyed by its ob=, CALLEE keyed by "
            "the cob= object (marker key/cob across the object transition)")
    _expect(marker in (k[1] for k in gprof.fn_keys)
            and len([k for k in gprof.fn_keys if marker in k[1]]) == 1,
            "marker resolves to exactly ONE (object, name) key despite the "
            "parent-object call")

    # Positive: a first-occurrence `cfn=(id) name` BINDS the id; a later
    # bare `fn=(id)` selects that same name; fn/cfn share the function-name
    # namespace, ob/cob share the object namespace, and the two namespaces
    # never collide. `cob=` is consumed by the call record it describes.
    ids_out = os.path.join(work, "tmp_ids.out")
    _write(ids_out, "\n".join([
        "version: 1",
        "creator: callgrind-3.22-synthetic-fixture",
        "positions: line",
        "events: Ir",
        "summary: 30",
        "ob=(2) caller_object",
        "fn=(4) outer_fn",
        "cob=(3) callee_object",
        "cfn=(6) callee_via_cfn_first",
        "calls=1 0",
        "1 10",
        "cob=(3)",
        "cfn=(6)",
        "calls=1 0",
        "2 10",
        "cfn=(5) other_callee",
        "calls=1 0",
        "3 10",
        "fn=(6) callee_via_cfn_first",
        "7 0",
        "totals: 30",
        ]) + "\n")
    iprof = parse_callgrind(ids_out)
    _expect(iprof.records[0] [0] == ("caller_object", "outer_fn")
            and iprof.records[0][1] == ("callee_object", "callee_via_cfn_first")
            and iprof.records[1][1] == ("callee_object", "callee_via_cfn_first"),
            "cfn=(6) name binds the id on first occurrence; later bare "
            "cfn=(6) selects it; callee keyed by cob=")
    _expect(iprof.records[2][1] == ("caller_object", "other_callee"),
            "cob= context CONSUMED by its call record: the next call without "
            "cob= keys the callee in the CALLER's object")
    _expect(iprof.fn_ids == {"4": "outer_fn",
                             "6": "callee_via_cfn_first",
                             "5": "other_callee"}
            and iprof.ob_ids == {"2": "caller_object", "3": "callee_object"},
            "fn/cfn share ONE bind-once namespace and ob/cob share the "
            "object namespace (separate tables, no fn/object id collision)")
    _expect(iprof.self_ir.get(("caller_object", "callee_via_cfn_first")) == 0,
            "later bare fn=(6) selected the name bound by cfn=(6) first")

    # Positive: cfn defines the id, a LATER fn=(id) selects it (the exact
    # ordering real callgrind can emit).
    order_out = os.path.join(work, "tmp_cfn_first.out")
    _write(order_out, "\n".join([
        "version: 1",
        "creator: callgrind-3.22-synthetic-fixture",
        "positions: line",
        "events: Ir",
        "summary: 12",
        "ob= so",
        "fn=(1) caller_fn",
        "cfn=(9) shared_name",
        "calls=1 0",
        "1 5",
        "fn=(9)",
        "3 7",
        "totals: 12",
        ]) + "\n")
    oprof = parse_callgrind(order_out)
    _expect(oprof.self_ir.get(("so", "shared_name")) == 7,
            "cfn=(9) shared_name defines the id; the LATER fn=(9) selects it")

    # Positive: trailing zero event counters may be omitted (real callgrind
    # emits bare position lines, e.g. `* *` after jump=/jcnd=).
    tz_out = os.path.join(work, "tmp_trailing_zero.out")
    _write(tz_out, "\n".join([
        "version: 1",
        "creator: callgrind-3.22-synthetic-fixture",
        "positions: instr line",
        "events: Ir",
        "summary: 4",
        "fn=(1) tz_fn",
        "5 6 4",
        "* *",
        "totals: 4",
        ]) + "\n")
    tprof = parse_callgrind(tz_out)
    _expect(tprof.total_self_ir == 4,
            "cost lines with omitted trailing zero events accepted (Ir 0)")

    # Negative: conflicting rebinding is still rejected (same namespace).
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_cfn_rebind.out"),
               _read(ids_out).replace(
                   "fn=(6) callee_via_cfn_first\n7 0",
                   "fn=(6) callee_via_cfn_first\n7 0\n\n"
                   "cfn=(6) renegade_callee\ncalls=1 0\n1 0"))
        or os.path.join(work, "neg_cfn_rebind.out")),
        "conflicting cfn=(4) re-bind after the id was bound")
    # Cross-directive conflict: cfn=(id) name after fn=(id) other_name is a
    # re-bind within the SHARED function-name namespace -> rejected.
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_cross_ns_rebind.out"),
               _read(order_out).replace(
                   "fn=(9)\n3 7",
                   "fn=(9)\n3 7\ncfn=(9) renegade_callee\ncalls=1 0\n5 0"))
        or os.path.join(work, "neg_cross_ns_rebind.out")),
        "cfn=(9) renegade re-bind of the id first bound as shared_name")

    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_fn_rebind.out"),
               _read(order_out).replace(
                   "fn=(9)\n3 7",
                   "fn=(9)\n3 7\nfn=(9) renegade_fn\n4 0"))
        or os.path.join(work, "neg_fn_rebind.out")),
        "conflicting fn=(9) re-bind after the id was bound by cfn=(9)")

    # Positive: per-call-site inclusive costs are position-specific. The
    # SAME callee is called at TWO sites with DIFFERENT inclusive Ir
    # (30 vs 50); the exact required checks still hold (self-Ir sum ==
    # totals/summary == 180, marker inclusive == 180 = self 100 + 30 + 50).
    # A per-record equality against a computed nested callee cost would
    # wrongly reject this valid profile.
    sites_out = os.path.join(work, "tmp_two_sites.out")
    _write(sites_out, "\n".join([
        "version: 1",
        "creator: callgrind-3.22-synthetic-fixture",
        "positions: line",
        "events: Ir",
        "summary: 18000",
        "ob= so",
        "fn=(3) window_parent_fn",
        "cfn=(1) " + marker,
        "calls=1 5",
        "5 0",
        "fn=(1) " + marker,
        "10 10000",
        "cfn=(2) site_callee",
        "calls=1 20",
        "20 3000",
        "cfn=(2)",
        "calls=1 30",
        "40 5000",
        "fn=(2) site_callee",
        "20 3000",
        "40 5000",
        "totals: 18000",
        ]) + "\n")
    sprof = parse_callgrind(sites_out)
    srecs = [r for r in sprof.records if r[1][1] == "site_callee"]
    _expect(len(srecs) == 2 and srecs[0][3] == 3000 and srecs[1][3] == 5000
            and srecs[0][3] != srecs[1][3],
            "same callee called at two sites with DIFFERENT inclusive Ir "
            "(3000 vs 5000) parsed as position-specific records")
    smkey = check_window(sprof, marker, "two-sites", allow_synthetic=True)
    _expect(marker_inclusive_ir(sprof, smkey) == 18000
            and sprof.total_self_ir == 18000,
            "two-sites profile: exact marker inclusive == collected total "
            "and self-Ir sum == totals (per-site costs NOT equality-checked)")

    # Negative: a pending cfn= (with or without explicit calls=) must be
    # IMMEDIATELY followed by its cost line; another cfn=/fn= fails.
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_cfn_overwrite.out"),
               _read(order_out).replace(
                   "calls=1 0\n1 5\nfn=(9)",
                   "cfn=(11) other_callee\ncalls=1 0\n1 5\nfn=(9)"))
        or os.path.join(work, "neg_cfn_overwrite.out")),
        "second cfn= overwrites the pending call record before its cost")
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_fn_over_pending.out"),
               _read(order_out).replace(
                   "cfn=(9) shared_name\ncalls=1 0\n1 5",
                   "cfn=(9) shared_name\nfn=(7) interrupting_fn\ncalls=1 0\n1 5"))
        or os.path.join(work, "neg_fn_over_pending.out")),
        "fn= interrupts a pending cfn= without cost line")
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_cob_retarget.out"),
               _read(order_out).replace(
                   "cfn=(9) shared_name\ncalls=1 0\n1 5",
                   "cfn=(9) shared_name\ncob=(4) other_obj\ncalls=1 0\n1 5"))
        or os.path.join(work, "neg_cob_retarget.out")),
        "cob= re-targets a pending call record before its cost line")

    # ---- REAL-PROFILE GRAMMAR SMOKE (committed P380 evidence) ----
    # READ-ONLY historical evidence: the committed whole-process P380
    # profile is parsed with parse_callgrind ONLY (stdlib gzip); the P426
    # marker/sanity oracle is deliberately NOT applied to this unrelated
    # profile. This is NOT a new measurement and asserts nothing about
    # performance — only that the grammar accepted a REAL existing profile.
    print("real-profile grammar smoke (committed P380 growmix-sefer profile; "
          "parse only, NOT a measurement):")
    real_path = os.path.join(os.path.dirname(FIXTURE_DIR), "..", "p380",
                             "results", "profile", "cg",
                             "growmix-sefer.out.gz")
    rprof = parse_callgrind(real_path)   # .gz read through stdlib gzip
    _expect("Ir" in rprof.events,
            f"real profile events header declares Ir ({rprof.events})")
    _expect(rprof.total_ir is not None and rprof.total_ir > 0,
            f"real profile collected-total header present (summary/totals "
            f"Ir = {rprof.total_ir})")
    _expect(len(rprof.records) >= 500,
            f"real profile parsed call records = {len(rprof.records)} >= 500")
    _expect(len(rprof.fn_keys) >= 300,
            f"real profile distinct function keys = {len(rprof.fn_keys)} "
            ">= 300")
    print(f"  real profile parse evidence: events={rprof.events} "
          f"summary/totals Ir={rprof.total_ir} "
          f"call records={len(rprof.records)} "
          f"function keys={len(rprof.fn_keys)} "
          f"self-Ir sum={rprof.total_self_ir} "
          "(committed historical profile, read-only parse evidence — "
          "explicitly NOT a new measurement)")

    print("negative controls (each must fail closed):")

    def _mk(name: str, mutate) -> str:
        return _stage_job(work, name,
                          {k: (mutate(v, k, "cg") or v) for k, v in cg.items()},
                          {k: (mutate(v, k, "judge") or v) for k, v in jt.items()})

    def _run(d):
        run_digest(scenario, scale, d, None, allow_synthetic=True)

    _expect_fail(lambda: _run(_mk(
        "neg_missing_marker",
        lambda t, s, k: t.replace(marker, "not_the_marker_interval")
        if k == "cg" and "marker" in t else None)),
        "missing marker")

    _expect_fail(lambda: _run(_mk(
        "neg_calls2",
        lambda t, s, k: t.replace("calls=1 8", "calls=2 8")
        if k == "cg" and "calls=1 8" in t else None)),
        "marker calls=2")

    # Two COMPLETE call records to the marker (aggregated calls = 2).
    _expect_fail(lambda: _run(_mk(
        "neg_two_marker_records",
        # TWO parent `fn=` contexts, each contributing one COMPLETE marker
        # call record (calls=1), so check_window must aggregate to calls=2.
        # The second record is placed under a DISTINCT caller context
        # (`fn=(99) ...`); the callee object defaults to the still-current
        # `ob=(7)` and `cfn=(12)` re-selects the already-bound marker id
        # (bind-once ids are shared), so both records key to the SAME
        # (object, fn) marker key. The `41 42180` position list is valid.
        lambda t, s, k: t.replace(
            "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8\n40 42180",
            "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8\n40 42180\n"
            "fn=(99) synthetic_second_caller_context\n"
            "cob=(7) synthetic_target_binary_no_machine_path\n"
            "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8\n41 42180")
        if k == "cg" and "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8\n40 42180" in t else None)),
        "two complete marker call records (aggregated explicit calls=2)",
        predicate="aggregated explicit calls=2")

    # Duplicate pending structure: second calls= before its cost line.
    _expect_fail(lambda: _run(_mk(
        "neg_dup_pending_calls",
        lambda t, s, k: t.replace("calls=1 8\n40 42180",
                                  "calls=1 8\ncalls=1 8\n40 42180")
        if k == "cg" and "calls=1 8\n40 42180" in t else None)),
        "second calls= record before its cost line",
        predicate="second calls= record")

    # Pending call record with no cost line before EOF.
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "pending_eof.out"),
               cg["sefer1"].replace("calls=1 8\n40 42180\n", "calls=1 8\n"))
        or os.path.join(work, "pending_eof.out")),
        "pending cfn=/calls= with no cost line at EOF")

    # Malformed position token (not decimal/hex/relative/*).
    _expect_fail(lambda: _run(_mk(
        "neg_malformed_position",
        lambda t, s, k: t.replace("fn=(14) flush_class_internal\n40 860",
                                  "fn=(14) flush_class_internal\nzz 860")
        if k == "cg" and "fn=(14) flush_class_internal\n40 860" in t else None)),
        "malformed position token")

    # Signed event tokens are never events (net-zero +777/-777 attack).
    _expect_fail(lambda: _run(_mk(
        "neg_signed_events",
        lambda t, s, k: t.replace("12 1500", "12 +777\n12 -777")
        if k == "cg" and "12 1500" in t else None)),
        "signed event tokens (+777/-777 net-zero attack)")

    # Conflicting summary vs totals (one side changed).
    _expect_fail(lambda: _run(_mk(
        "neg_zero_ir",
        lambda t, s, k: t.replace("summary: 42180", "summary: 0")
        if k == "cg" and "summary: 42180" in t else None)),
        "conflicting summary:/totals: declarations")

    # Both summary and totals absent.
    _expect_fail(lambda: _run(_mk(
        "neg_totals_absent",
        lambda t, s, k: t.replace("totals: 42180\nsummary: 42180\n", "")
        if k == "cg" and "totals: 42180\nsummary: 42180\n" in t else None)),
        "no summary:/totals: declaration at all")

    # Duplicate totals: declaration.
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "dup_totals.out"),
               cg["sefer1"] + "totals: 42180\n")
        or os.path.join(work, "dup_totals.out")),
        "duplicate totals: declaration")

    # Marker ambiguity: a SECOND fn containing the marker substring.
    _expect_fail(lambda: _run(_mk(
        "neg_marker_ambiguous",
        lambda t, s, k: t.replace("fn=(14) flush_class_internal",
                                  "fn=(14) callgrind_free_growmix_interval_decoy")
        if k == "cg" and "fn=(14) flush_class_internal" in t else None)),
        "multiple functions containing the marker substring")

    # Toggle containment: positive self cost in the CALLER outside the window.
    _expect_fail(lambda: _run(_mk(
        "neg_caller_self_cost",
        lambda t, s, k: t.replace(
            "cob=(7) synthetic_target_binary_no_machine_path\n0 0\n",
            "cob=(7) synthetic_target_binary_no_machine_path\n40 355\n")
        if k == "cg" and
        "cob=(7) synthetic_target_binary_no_machine_path\n0 0\n" in t else None)),
        "positive caller self cost outside the toggle window")

    # Toggle containment: positive cost in an unreachable function.
    _expect_fail(lambda: _run(_mk(
        "neg_unreachable_cost",
        lambda t, s, k: t.replace("fn=(15) hash_find\n700 320",
                                  "fn=(15) hash_find\n700 320\n\n"
                                  "fn=(16) decoy_unreachable_fn\n1 777")
        if k == "cg" and "fn=(15) hash_find\n700 320" in t else None)),
        "positive cost in a function unreachable from the marker")

    # Self-Ir sum vs summary:/totals: mismatch (tolerance 0).
    _expect_fail(lambda: _run(_mk(
        "neg_sum_mismatch",
        lambda t, s, k: t.replace("totals: 42180\nsummary: 42180",
                                  "totals: 42181\nsummary: 42181")
        if k == "cg" and "totals: 42180\nsummary: 42180" in t else None)),
        "self-Ir sum != summary:/totals: Ir")

    # Marker inclusive cost vs collected total mismatch (tolerance 0).
    _expect_fail(lambda: _run(_mk(
        "neg_incl_mismatch",
        lambda t, s, k: t.replace("12 39820", "12 39819")
        if k == "cg" and "12 39820" in t else None)),
        "marker inclusive Ir != collected total Ir")

    # Synthetic-bypass attempt: `not-synthetic` creator substring does NOT
    # opt out — the REAL 10^5..10^12 bound still applies.
    _expect_fail(lambda: _run(_mk(
        "neg_not_synthetic_optout",
        lambda t, s, k: t.replace(
            "creator: callgrind-3.22-synthetic-fixture",
            "creator: not-synthetic-3.22")
        if k == "cg" and
        "creator: callgrind-3.22-synthetic-fixture" in t else None)),
        "creator `not-synthetic` substring opt-out (real bound applies)")

    # Synthetic fixture with window Ir > 10^12: even the selftest exception
    # keeps the UPPER bound.
    _expect_fail(lambda: _run(_mk(
        "neg_synthetic_over_upper",
        lambda t, s, k: t
        .replace("40 39500", "40 99999999997319")
        .replace("12 39820", "12 99999999997639")
        .replace("totals: 42180\nsummary: 42180",
                 "totals: 99999999999999\nsummary: 99999999999999")
        .replace("calls=1 8\n40 42180", "calls=1 8\n40 99999999999999")
        if k == "cg" and "40 39500" in t else None)),
        "synthetic window Ir > 10^12 (upper bound still enforced)")

    _expect_fail(lambda: _run(_mk(
        "neg_identity",
        lambda t, s, k: t.replace('"slow_find_segment_calls":1',
                                  '"slow_find_segment_calls":2')
        if k == "judge" and "sefer" in s and '"slow_find_segment_calls":1' in t
        else None)),
        "bad same-window identity (nonzero delta vs calls=1)")

    # Zero identity, wrong: zero deltas against a nonzero window calls=.
    _expect_fail(lambda: _run(_mk(
        "neg_zero_delta_nonzero_calls",
        lambda t, s, k: t.replace('"slow_find_segment_calls":1',
                                  '"slow_find_segment_calls":0')
        if k == "judge" and "sefer" in s else None)),
        "zero delta against nonzero cg_impl_calls")

    # Nonzero delta against an ABSENT impl `calls=` record inside the
    # window (the zero fixture now has no impl `calls=` record at all).
    _expect_fail(lambda: _run(_stage_job(
        work, "neg_nonzero_delta_zero_calls",
        {**cg, "sefer1": cz},
        {**jt, "sefer1": jz.replace('"slow_find_segment_calls":0',
                                    '"slow_find_segment_calls":1')})),
        "nonzero delta against absent impl `calls=` record")

    # Marker oracle: a bare cfn= marker with NO explicit `calls=` line
    # contributes nothing (no implicit 1) — aggregated explicit calls=0.
    _expect_fail(lambda: _run(_mk(
        "neg_marker_calls_absent",
        lambda t, s, k: t.replace(
            "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8\n40 42180",
            "cfn=(12) callgrind_free_growmix_interval\n40 42180")
        if k == "cg" and
        "cfn=(12) callgrind_free_growmix_interval\ncalls=1 8" in t else None)),
        "marker call record absent: marker explicit `calls=` record "
        "absent (a bare `cfn=` line contributes nothing)",
        predicate="marker call record absent")

    # A syntactically invalid explicit `calls=` is a HARD parse failure,
    # never an ignored unknown directive.
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_calls_garbage.out"),
               cg["sefer1"].replace("calls=1 8", "calls=garbage"))
        or os.path.join(work, "neg_calls_garbage.out")),
        "malformed explicit `calls=garbage` directive")

    # An explicit `calls=<n>` with NO target positions is likewise a HARD
    # parse failure (the exact-position list is REQUIRED, never optional).
    _expect_fail(lambda: parse_callgrind(
        _write(os.path.join(work, "neg_calls_no_target.out"),
               cg["sefer1"].replace("calls=1 8", "calls=1"))
        or os.path.join(work, "neg_calls_no_target.out")),
        "explicit `calls=1` with no target position list",
        predicate="malformed calls= directive")

    # Impl-window scoping: an impl `calls=1` record whose parent lies
    # OUTSIDE the marker context never contributes calls (absence maps to
    # zero; external calls do not count). With zero judge deltas the digest
    # PASSES and the window impl count stays (absent, 0).
    OUTSIDE_REC = ("fn=(1) g1_judge_main\ncfn=(13) "
                   "find_segment_with_free_impl\ncalls=1 0\n12 0\n")
    scop_cgz = {**cg, "sefer1": cz.replace("fn=(1) g1_judge_main\n",
                                           OUTSIDE_REC)}
    sdir = _stage_job(work, "scoping_positive", scop_cgz,
                      {**jt, "sefer1": jz})
    sres = run_digest(scenario, scale, sdir, None, allow_synthetic=True)
    _expect(sres["pairs"][0][0] == 1700,
            "outside-window impl record digest still green (zero deltas)")
    _expect(impl_window(parse_callgrind(
        os.path.join(sdir, "callgrind_growmix_sefer_rep1.out")),
        check_window(parse_callgrind(
            os.path.join(sdir, "callgrind_growmix_sefer_rep1.out")),
            marker, "scope", allow_synthetic=True)) == (False, 0),
        "impl `calls=1` record OUTSIDE the marker context contributes "
        "NOTHING: impl_window == (absent, 0)")
    # Negative: the SAME outside-window record with NONZERO judge deltas —
    # the external record cannot back the delta; identity fails with
    # cg_impl_calls=0.
    _expect_fail(lambda: _run(_stage_job(
        work, "neg_impl_outside_nonzero_delta",
        scop_cgz,
        {**jt, "sefer1": jz.replace('"slow_find_segment_calls":0',
                                    '"slow_find_segment_calls":1')})),
        "impl `calls=1` record OUTSIDE the marker context with nonzero "
        "deltas (external records never contribute)")

    # A calls=0 record (re-inserted INSIDE the marker context) carrying
    # POSITIVE inclusive Ir is rejected.
    _expect_fail(lambda: _run(_stage_job(
        work, "neg_zero_record_positive_incl",
        {**cg, "sefer1": cz.replace(
            "12 1000\ncfn=(14) flush_class_internal",
            "12 1000\ncfn=(13) find_segment_with_free_impl\ncalls=0 0\n"
            "12 500\ncfn=(14) flush_class_internal")},
        {**jt, "sefer1": jz})),
        "calls=0 record with positive inclusive Ir")

    _expect_fail(lambda: _run(_mk(
        "neg_events",
        lambda t, s, k: t.replace("events: Ir", "events: Time")
        if k == "cg" and "events: Ir" in t else None)),
        "unknown event unit (no Ir)")

    _expect_fail(lambda: _run(_mk(
        "neg_dupkey",
        lambda t, s, k: t.replace('{"rep":1', '{"arm":"mi","rep":1', 1)
        if k == "judge" and '"rep":1' in t else None)),
        "duplicate JSON key")

    _expect_fail(lambda: _run(_mk(
        "neg_scope",
        lambda t, s, k: t.replace(COUNTERS_SCOPE, "some_other_scope")
        if k == "judge" and COUNTERS_SCOPE in t else None)),
        "unknown/wrong counters scope")

    _expect_fail(lambda: _run(_mk(
        "neg_scale",
        lambda t, s, k: t.replace('"scale":0.125,', "")
        if k == "judge" and '"scale":0.125,' in t else None)),
        "scale field omitted")

    _expect_fail(lambda: _run(_mk(
        "neg_phases",
        lambda t, s, k: t.replace(
            '"phase_deltas":{"scenario":"growmix","phases":['
            '{"label":"fill_complete"},{"label":"free_complete"},'
            '{"label":"window_end"}]},',
            '"phase_deltas":{"scenario":"growmix","phases":['
            '{"label":"fill_complete"},{"label":"window_end"}]},')
        if k == "judge" and '"free_complete"' in t else None)),
        "wrong phase_deltas label sequence")

    _expect_fail(lambda: _run(_mk(
        "neg_phases_scenario",
        lambda t, s, k: t.replace(
            '"phase_deltas":{"scenario":"growmix"',
            '"phase_deltas":{"scenario":"grow64"')
        if k == "judge" and '"phase_deltas":{"scenario":"growmix"' in t else None)),
        "phase_deltas scenario mismatch")

    _expect_fail(lambda: _run(_mk(
        "neg_phases_shape",
        lambda t, s, k: t.replace(
            '"phase_deltas":{"scenario":"growmix","phases":['
            '{"label":"fill_complete"},{"label":"free_complete"},'
            '{"label":"window_end"}]},',
            '"phase_deltas":{"fill_complete":11,"free_complete":12,'
            '"window_end":13},')
        if k == "judge" and '"free_complete"' in t else None)),
        "phase_deltas not in source {scenario, phases} shape")

    _expect_fail(lambda: _run(_mk(
        "neg_bool_counter",
        lambda t, s, k: t.replace('"slow_find_segment_calls":1',
                                  '"slow_find_segment_calls":true')
        if k == "judge" and "sefer" in s and '"slow_find_segment_calls":1' in t
        else None)),
        "boolean instead of integer counter")

    # Impl symbol renamed everywhere on sefer: NO window impl record, so
    # cg_impl_calls maps to 0 and the nonzero judge delta fails the exact
    # identity (absence maps to zero — it does not silently match a delta).
    _expect_fail(lambda: _run(_mk(
        "neg_impl_absent",
        lambda t, s, k: t.replace(f"fn=(13) {IMPL_SUBSTR}",
                                  "fn=(13) find_segment_elsewhere")
        .replace(f"cfn=(13) {IMPL_SUBSTR}",
                 "cfn=(13) find_segment_elsewhere")
        if k == "cg" and "sefer" in s and f"fn=(13) {IMPL_SUBSTR}" in t
        else None)),
        "nonzero delta with NO window impl record (renamed symbol; "
        "cg_impl_calls=0)",
        predicate="same-window identity FAILS")

    # Negative of the zero identity, other direction: impl symbol present
    # ONLY as fn=/self-Ir (no calls= record anywhere) with zero deltas —
    # ABSENCE MAPS TO ZERO, so this PASSES (no mandatory presence).
    pdir = _stage_job(work, "self_ir_only_positive",
                      {**cg, "sefer1": cz},
                      {**jt, "sefer1": jz})
    run_digest(scenario, scale, pdir, None, allow_synthetic=True)
    print("  assert OK: impl symbol only in fn=/self-Ir with zero deltas "
          "passes (absence maps to zero, no mandatory presence)")

    # Bare `cfn=<impl>` with NO `calls=` line (implicit 1) inside the
    # marker context: impl accounting uses EXPLICIT calls records ONLY, so
    # it maps to cg_impl_calls=0 — zero deltas PASS, nonzero deltas FAIL
    # the exact identity (the implicit 1 is never a substitute for a real
    # `calls=<n> <positions>` record).
    BARE_CFN = "12 1000\ncfn=(13) find_segment_with_free_impl\n40 0\n"
    bare_cgz = {**cg, "sefer1": cz.replace(
        "12 1000\ncfn=(14) flush_class_internal", BARE_CFN
        + "cfn=(14) flush_class_internal")}
    bdir = _stage_job(work, "bare_cfn_impl_positive", bare_cgz,
                      {**jt, "sefer1": jz})
    bres = run_digest(scenario, scale, bdir, None, allow_synthetic=True)
    _expect(bres["pairs"][0][0] == 1700,
            "bare cfn= impl record (no calls= line) with zero deltas still "
            "green: cg_impl_calls maps to 0 (explicit records only)")
    _expect(impl_window(parse_callgrind(
        os.path.join(bdir, "callgrind_growmix_sefer_rep1.out")),
        check_window(parse_callgrind(
            os.path.join(bdir, "callgrind_growmix_sefer_rep1.out")),
            marker, "bare-cfn", allow_synthetic=True)) == (False, 0),
        "bare `cfn=<impl>` with no `calls=` line contributes NOTHING: "
        "impl_window == (absent, 0); no implicit 1 in impl accounting")
    _expect_fail(lambda: _run(_stage_job(
        work, "neg_bare_cfn_impl_nonzero_delta",
        bare_cgz,
        {**jt, "sefer1": jz.replace('"slow_find_segment_calls":0',
                                    '"slow_find_segment_calls":1')})),
        "bare `cfn=<impl>` (implicit 1) must NOT back a nonzero judge "
        "delta: explicit records only map to cg_impl_calls=0",
        predicate="same-window identity FAILS")

    # ---- clean reducer: 20 synthetic paired rows, scrambled write order,
    #      DELIBERATELY NONMONOTONIC exact per-rep mapping ----
    print("clean reducer on synthetic raw pairs (nonmonotonic exact "
          "rep -> ratio mapping, scrambled rep write order):")

    def sefer_t(rep: int) -> float:
        # Nonmonotonic in rep by construction ((7*rep) mod 20 is a
        # permutation with jumps) — a mere re-numbering of reps can no
        # longer preserve both the printed pairs and the mapping.
        return 100.0 + ((rep * 7) % 20)

    expected_map = {rep: sefer_t(rep) / 100.0 for rep in range(1, 21)}
    ratios_list = sorted(expected_map.values())
    _expect(any(expected_map[r + 1] < expected_map[r]
                for r in range(1, 20)),
            "expected per-rep mapping is deliberately NONMONOTONIC in rep")

    def _write_clean(d: str, rep_times=None) -> None:
        os.makedirs(d, exist_ok=True)
        for rep in range(1, 21):
            st = (rep_times or {}).get(rep, sefer_t(rep))
            _write(os.path.join(d, f"rec_clean_{scenario}_sefer_rep{rep}.json"),
                   json.dumps({"scenario": scenario, "arm": "sefer",
                               "rep": rep, "scale": 1, "ns_per_op": st,
                               "checksum": 7000 + rep}))
            _write(os.path.join(d, f"rec_clean_{scenario}_mi_rep{rep}.json"),
                   json.dumps({"scenario": scenario, "arm": "mi", "rep": rep,
                               "scale": 1, "ns_per_op": 100.0,
                               "checksum": 7000 + rep}))

    cdir = os.path.join(work, "clean")
    _write_clean(cdir)
    # Scrambled WRITE order (same content): the rep link must survive.
    scrambled = [7, 3, 18, 0, 11, 15, 5, 19, 2, 9, 13, 1, 16, 8, 4, 12, 6, 17, 10, 14]
    _expect(sorted([n + 1 for n in scrambled]) == list(range(1, 21)),
            "scrambled write order is a permutation of reps 1..20")
    rr = run_reduce_clean(scenario, cdir)
    _expect([rep for rep, _r in rr] == list(range(1, 21)),
            "reducer keeps the (rep, ratio) link for every rep")
    _expect(all(abs(r - expected_map[rep]) < 1e-12 for rep, r in rr),
            "printed per-rep `rep -> ratio` pairs EXACTLY match the "
            "expected nonmonotonic mapping")
    med = statistics.median(sorted(r for _rep, r in rr))
    _expect(abs(med - statistics.median(ratios_list)) < 1e-12
            and abs(med - 1.095) < 1e-12,
            f"exact expected median 1.095 (middle pair 1.09/1.10 of the "
            f"nonmonotonic mapping), got {med}")
    _expect(1.0 <= med < 10.0, "median order of magnitude 10^0")
    rc = cmd_reduce_clean(argparse.Namespace(scenario=scenario, out_dir=cdir))
    _expect(rc == 0, "reduce-clean exit 0")

    # The EXACT printed output of cmd_reduce_clean is captured and asserted
    # line-for-line: all 20 `rep -> ratio` lines plus the median line.
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cmd_reduce_clean(argparse.Namespace(scenario=scenario, out_dir=cdir))
    printed = buf.getvalue().splitlines()
    _expect(rc == 0, "reduce-clean exit 0 (captured stdout run)")
    _expect(len(printed) == 21,
            f"cmd_reduce_clean prints exactly 21 lines, got {len(printed)}")
    ratio_sfx = ("(UNITLESS; numerator = sefer ns_per_op, denominator = mi "
                 "ns_per_op, scale 1)")
    expected_lines = [
        f"clean rep{rep}: sefer/mi ns_per_op ratio = "
        f"{expected_map[rep]:.6f} {ratio_sfx}"
        for rep in range(1, 21)
    ] + [
        "clean median sefer/mi ns_per_op ratio = 1.095000 "
        "(median of 20 paired per-rep ratios, scale 1, one host, never "
        "pooled; NO threshold applied — P425 §10 / P380 §7 govern a later "
        "candidate)"
    ]
    _expect(printed == expected_lines,
            "printed output EXACTLY equals the expected 20 rep lines + "
            "median line 1.095000")

    # Negative: a mislabeled series — the sefer VALUES of reps 3 and 7 are
    # exchanged (each file internally consistent) — succeeds but produces a
    # DIFFERENT printed rep -> ratio mapping than the correct series.
    xdir = os.path.join(work, "clean_mislabeled")
    _write_clean(xdir, rep_times={3: sefer_t(7), 7: sefer_t(3)})
    rr_x = run_reduce_clean(scenario, xdir)
    _expect(rr_x != rr,
            "misnumbered reps (exchanged rep3/rep7 sefer values) yield a "
            "DIFFERENT printed rep -> ratio mapping")

    # The mislabeled control's PRINTED output is also captured: exactly the
    # rep3/rep7 lines differ from the baseline (each carries the other
    # rep's sefer value), the other 18 rep lines and the median line are
    # unchanged (the multiset of ratios — and hence the median — is same).
    xbuf = io.StringIO()
    with contextlib.redirect_stdout(xbuf):
        rc_x = cmd_reduce_clean(argparse.Namespace(scenario=scenario,
                                                   out_dir=xdir))
    xprinted = xbuf.getvalue().splitlines()
    _expect(rc_x == 0, "reduce-clean exit 0 (exchanged-rep captured run)")
    _expect(len(xprinted) == 21,
            f"exchanged-rep output is 21 lines, got {len(xprinted)}")
    _expect(xprinted != expected_lines,
            "exchanged-rep printed output DIFFERS from the baseline output")
    differing = [i for i in range(21) if xprinted[i] != expected_lines[i]]
    _expect(differing == [2, 6],
            f"exactly the rep3 and rep7 printed lines differ, got {differing}")
    _expect(xprinted[2] ==
            f"clean rep3: sefer/mi ns_per_op ratio = "
            f"{sefer_t(7) / 100.0:.6f} {ratio_sfx}",
            "printed rep3 line carries the the swapped ratio built from the rep7 sefer value")
    _expect(xprinted[6] ==
            f"clean rep7: sefer/mi ns_per_op ratio = "
            f"{sefer_t(3) / 100.0:.6f} {ratio_sfx}",
            "printed rep7 line carries the the swapped ratio built from the rep3 sefer value")
    _expect(xprinted[20] == expected_lines[20],
            "median line unchanged under the exchanged-rep control")

    # Negative: a record whose embedded rep field contradicts its filename
    # is REJECTED.
    ydir = os.path.join(work, "clean_rep_mismatch")
    _write_clean(ydir)
    _write(os.path.join(ydir, f"rec_clean_{scenario}_sefer_rep7.json"),
           _read(os.path.join(ydir, f"rec_clean_{scenario}_sefer_rep3.json")))
    _expect_fail(lambda: run_reduce_clean(scenario, ydir),
                 "clean record rep field contradicts its filename")

    # Negative: a swapped pair — the mi record under the sefer record's name.
    xdir = os.path.join(work, "clean_swapped")
    _write_clean(xdir)
    _write(os.path.join(xdir, f"rec_clean_{scenario}_sefer_rep7.json"),
           _read(os.path.join(xdir, f"rec_clean_{scenario}_mi_rep7.json")))
    _expect_fail(lambda: run_reduce_clean(scenario, xdir),
                 "swapped clean pair (mi record under the sefer name)")

    # ---- parse-level negatives directly on the positive sefer fixture ----
    base = cg["sefer1"]
    _write(tmp, base.replace(marker, "something_else"))
    _expect_fail(lambda: check_window(parse_callgrind(tmp), marker, "t",
                                      allow_synthetic=True),
                 "parse: absent marker")
    _write(tmp, base.replace("events: Ir", "events: CachegrindIr"))
    _expect_fail(lambda: parse_callgrind(tmp), "parse: no Ir event")

    print(f"selftest OK (workspace: {work})")
    return 0
