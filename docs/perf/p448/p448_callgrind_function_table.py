#!/usr/bin/env python3
"""P448 offline Callgrind per-function Ir table in P433 style.

Strictly OFFLINE: reads only committed/archived raw Callgrind profiles under
`docs/perf/p448/results/<scenario>/callgrind_<scenario>_<arm>_rep<r>.out`
(scenario in {growmix, grow64}; arm in {sefer, mi}; reps 1..2), each paired
with its archived judge record `judge_p448_cg_<scenario>_<arm>_rep<r>.json` IN
the same directory. NOTHING is measured, built or profiled here. The raw
parser and marker helpers are IMPORTED from `docs/perf/p426/p426_callgrind.py`;
this script adds the P448 window oracle (same containment/accounting checks as
P426's oracle, but without the P426 10^5 lower Ir bound because the P448 bounded
batch is small), the P448 expected per-free count (16 grow64 / 416 growmix)
check, and profile-arm identity validation that does NOT trust the filename
alone: the paired judge record's root `scenario`/`arm` (and P448 route fields)
must match the cell label, and the raw profile header `cmd:` must carry a
recognizable exact `g1_wild_judge[.exe]` executable token followed by the
scenario/arm arguments matching the cell label. Missing executable token,
missing scenario/arm arguments, wrong/ambiguous arguments, or ambiguous
executable tokens all fail closed; arms are never inferred from path
substrings and the paired judge JSON alone is not sufficient when the
profile `cmd:` does not identify the arm.

Units: Ir = instruction count (instrumented diag build at scale 1) — NEVER
time, cycles, ns, cache or TLB behavior. The per-free denominator is the sum
of EXPLICIT `calls=` records to the profiled free symbol
`<g1_wild_judge::enabled::run::Run>::free` inside the marker window.

Commands:
  --check-report PATH   byte-compare the generated block in PATH (writes nothing)
  --print               print the generated block (writes nothing)
  --results-dir DIR     override the profiles directory
  --selftest            synthetic profile fixture + negative controls (temp dir)
  (default)             regenerate the generated block in the report and CSV
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PERF, "p426"))

from p426_callgrind import (  # noqa: E402
    SYNTHETIC_CREATOR,
    Fail,
    _reachable_keys,
    extract_marker,
    marker_inclusive_ir,
    parse_callgrind,
    reconcile_zero_calls,
)

RESULTS_DIR = os.path.join(HERE, "results")
REPORT_PATH = os.path.join(PERF, "P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md")
CSV_PATH = os.path.join(PERF, "P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE_summary.csv")
GENERATOR_REL = "docs/perf/p448/p448_callgrind_function_table.py"
REPORT_REL = "docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md"
CHECK_CMD = f"python -B -I {GENERATOR_REL} --check-report {REPORT_REL}"
SCENARIOS = ("growmix", "grow64")
ARMS = ("sefer", "mi")
REPS = (1, 2)
EXPECTED_FREE = {"grow64": 16, "growmix": 416}
EXPECTED_OPS = {k: 2 * v for k, v in EXPECTED_FREE.items()}
EXPECTED_CHECKSUM = {"grow64": 2048, "growmix": 455168}
MODE = "bounded_free_only_no_flush"
COUNTER_SCOPE = "per_marker_window"
EXPECTED_SEED = 1001
EXPECTED_SCALE = 1.0
JUDGE_JSON_PREFIX = "judge_p448_cg_"
FREE_SUBSTR = "run::Run>::free"
BEGIN_MARK = ("<!-- BEGIN GENERATED P448 SMALL-FREE-NO-FLUSH CALLGRIND "
              f"FUNCTION TABLE ({GENERATOR_REL}, verbatim) -->")
END_MARK = "<!-- END GENERATED P448 SMALL-FREE-NO-FLUSH CALLGRIND FUNCTION TABLE -->"


def fail(msg: str) -> None:
    raise Fail("p448_callgrind_function_table: " + msg)


def read_text(path: str) -> str:
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def strict_json_file(path: str) -> dict:
    def pairs_hook(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                fail(f"{path}: duplicate paired judge JSON key {key!r}")
            out[key] = value
        return out

    try:
        with open(path, "r", encoding="utf-8") as fh:
            rec = json.load(fh, object_pairs_hook=pairs_hook)
    except Fail:
        raise
    except Exception as exc:
        fail(f"{path}: invalid paired judge JSON: {exc}")
    if not isinstance(rec, dict):
        fail(f"{path}: paired judge record is not a JSON object")
    return rec


def read_profile_cmd(path: str) -> str:
    cmds = []
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if line.startswith("cmd:"):
            cmds.append(line[len("cmd:"):].strip())
        elif line.startswith(("ob=", "fn=", "cfn=", "cob=")):
            break
    unique = []
    for cmd in cmds:
        if cmd not in unique:
            unique.append(cmd)
    if not unique:
        fail(f"{path}: raw profile header has no cmd: line")
    if len(unique) != 1:
        fail(f"{path}: ambiguous multiple cmd: headers in profile ({unique!r})")
    if not unique[0]:
        fail(f"{path}: empty cmd: header in profile")
    return unique[0]


def tokenize_cmd(cmd: str, label: str) -> list[str]:
    tokens = []
    cur = []
    quote = None
    for ch in cmd:
        if quote is not None:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote = ch
        elif ch.isspace():
            if cur:
                tokens.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if quote is not None:
        fail(f"{label}: unterminated quote in profile cmd {cmd!r}")
    if cur:
        tokens.append("".join(cur))
    return tokens


def is_judge_exe(token: str) -> bool:
    base = token.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    return base in ("g1_wild_judge", "g1_wild_judge.exe")


def validate_cmd_identity(cmd: str, scenario: str, arm: str, label: str):
    tokens = tokenize_cmd(cmd, label)
    exe_idxs = [i for i, tok in enumerate(tokens) if is_judge_exe(tok)]
    if not exe_idxs:
        fail(
            f"{label}: profile cmd has no recognizable exact g1_wild_judge[.exe] "
            f"executable token (identity fails closed): {cmd!r}"
        )
    if len(exe_idxs) > 1:
        fail(f"{label}: ambiguous judge executable in profile cmd {cmd!r}")
    args = tokens[exe_idxs[0] + 1:]
    if not args:
        fail(
            f"{label}: profile cmd has no scenario/arm arguments after the "
            f"g1_wild_judge executable (profile does not identify arm; identity fails closed): {cmd!r}"
        )
    if len(args) < 2:
        fail(
            f"{label}: profile cmd has arguments {args!r} but no scenario/arm pair "
            "(profile does not identify arm; identity fails closed)"
        )
    if args[0] != scenario or args[1] != arm:
        fail(
            f"{label}: profile cmd arm identity {args[0]!r}/{args[1]!r} != expected "
            f"{scenario!r}/{arm!r} (profile swapped/relabelled)"
        )
    if len(args) >= 3 and args[2] != str(EXPECTED_SEED):
        fail(f"{label}: profile cmd seed {args[2]!r} != expected {EXPECTED_SEED}")
    if len(args) >= 4 and args[3] != "1":
        fail(f"{label}: profile cmd scale {args[3]!r} != expected 1")
    return (args[0], args[1])


def validate_judge_record(path: str, scenario: str, arm: str, rep: int, label: str) -> dict:
    rec = strict_json_file(path)
    if rec.get("scenario") != scenario:
        fail(f"{label}: paired judge scenario {rec.get('scenario')!r} != profile label {scenario!r}")
    if rec.get("arm") != arm:
        fail(
            f"{label}: paired judge arm {rec.get('arm')!r} != profile arm {arm!r} "
            "(profile/judge swapped or relabelled)"
        )
    if "rep" in rec and rec.get("rep") != rep:
        fail(f"{label}: paired judge rep {rec.get('rep')!r} != profile rep {rep}")
    if "slot_arm" in rec and rec.get("slot_arm") != arm:
        fail(f"{label}: paired judge slot_arm {rec.get('slot_arm')!r} != profile arm {arm!r}")
    if rec.get("seed") != EXPECTED_SEED:
        fail(f"{label}: paired judge seed {rec.get('seed')!r} != {EXPECTED_SEED}")
    scale = rec.get("scale")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or float(scale) != EXPECTED_SCALE:
        fail(f"{label}: paired judge scale {scale!r} != {EXPECTED_SCALE}")
    if rec.get("p448_diagnostic_only") is not True:
        fail(f"{label}: paired judge p448_diagnostic_only must be boolean true")
    expected = EXPECTED_FREE[scenario]
    if rec.get("ops") != EXPECTED_OPS[scenario]:
        fail(f"{label}: paired judge ops {rec.get('ops')!r} != {EXPECTED_OPS[scenario]}")
    if rec.get("checksum") != EXPECTED_CHECKSUM[scenario]:
        fail(f"{label}: paired judge checksum {rec.get('checksum')!r} != {EXPECTED_CHECKSUM[scenario]}")
    nf = rec.get("p448_no_flush")
    if not isinstance(nf, dict):
        fail(f"{label}: paired judge p448_no_flush must be an object")
    if nf.get("mode") != MODE:
        fail(f"{label}: paired judge p448_no_flush.mode {nf.get('mode')!r} != {MODE!r}")
    if nf.get("scenario") != scenario:
        fail(f"{label}: paired judge p448_no_flush.scenario {nf.get('scenario')!r} != {scenario!r}")
    if nf.get("exact_object_proto") is not False:
        fail(f"{label}: paired judge p448_no_flush.exact_object_proto must be boolean false")
    if nf.get("free_count") != expected or nf.get("expected_free_count") != expected:
        fail(f"{label}: paired judge free counts != expected {expected}")
    oracle = rec.get("p448_oracle")
    if arm == "sefer":
        if not isinstance(oracle, dict):
            fail(f"{label}: sefer paired judge p448_oracle must be an object")
        if oracle.get("applicable") is not True or oracle.get("counter_scope") != COUNTER_SCOPE:
            fail(f"{label}: sefer paired judge p448_oracle schema invalid")
        for key in ("real_flush_calls", "real_flush_blocks", "diverted_calls",
                    "diverted_blocks", "flush_events"):
            value = oracle.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or value != 0:
                fail(f"{label}: sefer paired judge p448_oracle.{key} must be 0")
        if oracle.get("free_count") != expected or oracle.get("expected_free_count") != expected:
            fail(f"{label}: sefer paired judge oracle free counts != expected {expected}")
    else:
        if oracle is not None:
            fail(f"{label}: {arm} paired judge p448_oracle must be null")
    return rec


def check_window_p448(profile, marker: str, label: str,
                      allow_synthetic: bool = False) -> tuple:
    """P448 marker-window oracle: unique marker, explicit calls=1,
    containment, self-Ir sum == total, marker inclusive == total, calls=0
    zero-inclusive. The P426 real lower bound (10^5) is deliberately absent
    because a bounded 16/416-free window can be below it; the upper bound
    (10^12) and all accounting checks remain fail closed."""
    if profile.creator == SYNTHETIC_CREATOR and not allow_synthetic:
        fail(f"{label}: reserved synthetic creator requires allow_synthetic=True")
    mkey = extract_marker(profile, marker)
    explicit = [
        (caller, calls)
        for caller, callee, calls, _incl, _what, is_explicit in profile.records
        if callee == mkey and is_explicit and caller is not None
    ]
    if not explicit:
        fail(f"{label}: marker {mkey[1]} has NO explicit calls= record inside a caller fn= block")
    calls = sum(c for _caller, c in explicit)
    if calls != 1:
        fail(f"{label}: marker {mkey[1]} has aggregated explicit calls={calls}, expected exactly 1")
    if profile.self_ir.get(mkey, 0) <= 0:
        fail(f"{label}: marker {mkey[1]} carries no self Ir")
    reach = _reachable_keys(profile, mkey)
    for key, ir in sorted(profile.self_ir.items()):
        if ir > 0 and key != mkey and key not in reach:
            fail(f"{label}: function {key[1]!r} has positive self Ir outside the marker window")
    total = profile.total_ir
    if profile.total_self_ir != total:
        fail(f"{label}: self Ir sum {profile.total_self_ir} != summary/totals {total}")
    reconcile_zero_calls(profile)
    if marker_inclusive_ir(profile, mkey) != total:
        fail(f"{label}: marker inclusive Ir != collected total Ir {total}")
    if total <= 0 or total > 10 ** 12:
        fail(f"{label}: window Ir {total} outside (0, 10^12]")
    return mkey


def object_basename(obj: str) -> str:
    return obj.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def analyze_profile(path: str, scenario: str, arm: str, rep: int,
                    expected_free: int | None = None,
                    allow_synthetic: bool = False,
                    judge_path: str | None = None,
                    require_identity: bool = True) -> dict:
    prof = parse_callgrind(path)
    marker = f"callgrind_free_{scenario}_interval"
    label = f"{scenario} {arm} rep{rep}"
    if require_identity:
        if judge_path is None:
            fail(f"{label}: paired judge JSON path is required for identity validation")
        validate_judge_record(judge_path, scenario, arm, rep, label)
        validate_cmd_identity(read_profile_cmd(path), scenario, arm, label)
    mkey = check_window_p448(prof, marker, label, allow_synthetic=allow_synthetic)
    window = _reachable_keys(prof, mkey)
    window.add(mkey)
    total = prof.total_ir
    fns = [(k, v) for k, v in prof.self_ir.items() if k in window]
    ssum = sum(v for _k, v in fns)
    if ssum != total:
        fail(f"{label}: sum of window self Ir {ssum} != total {total}")
    incoming: dict = {}
    free_keys = set()
    free_calls = 0
    for caller, callee, calls, _incl, _what, explicit in prof.records:
        if not explicit or caller is None or caller not in window:
            continue
        if callee in window:
            incoming[callee] = incoming.get(callee, 0) + calls
        if FREE_SUBSTR in callee[1]:
            free_keys.add(callee)
            free_calls += calls
    if len(free_keys) > 1:
        fail(f"{label}: free-symbol substring matches multiple symbols")
    if len(free_keys) == 1:
        if expected_free is not None and free_calls != expected_free:
            fail(f"{label}: free_calls_under_marker {free_calls} != P448 expected {expected_free}")
    elif expected_free is not None:
        fail(f"{label}: no explicit calls= record for free symbol {FREE_SUBSTR!r}")
    rows = []
    for key, self_ir in sorted(fns, key=lambda kv: (-kv[1], kv[0])):
        rows.append({
            "object": object_basename(key[0]),
            "function": key[1],
            "self_ir": self_ir,
            "incoming_calls": incoming.get(key),
        })
    return {
        "scenario": scenario,
        "arm": arm,
        "repeat": rep,
        "marker_fn": mkey[1],
        "total_ir": total,
        "marker_self_ir": prof.self_ir.get(mkey, 0),
        "rows": rows,
        "free_fn": sorted(free_keys)[0][1] if free_keys else None,
        "free_calls": free_calls if free_keys else None,
    }


def cell_paths(results_dir: str, scenario: str, arm: str, rep: int) -> tuple[str, str]:
    directory = os.path.join(results_dir, scenario)
    profile = os.path.join(directory, f"callgrind_{scenario}_{arm}_rep{rep}.out")
    judge = os.path.join(directory, f"{JUDGE_JSON_PREFIX}{scenario}_{arm}_rep{rep}.json")
    return profile, judge


def collect(results_dir: str, allow_synthetic: bool = False) -> list[dict]:
    specs = [(s, a, r) for s in SCENARIOS for a in ARMS for r in REPS]
    any_profile = any(os.path.isfile(cell_paths(results_dir, s, a, r)[0]) for s, a, r in specs)
    any_judge = any(os.path.isfile(cell_paths(results_dir, s, a, r)[1]) for s, a, r in specs)
    if not any_profile and not any_judge:
        return []
    missing = []
    for scenario, arm, rep in specs:
        profile, judge = cell_paths(results_dir, scenario, arm, rep)
        if not os.path.isfile(profile):
            missing.append(f"profile {scenario} {arm} rep{rep}")
        if not os.path.isfile(judge):
            missing.append(f"judge JSON {scenario} {arm} rep{rep}")
    if missing:
        fail(f"incomplete P448 Callgrind archive; missing cells/evidence: {missing}")
    cells = []
    for scenario, arm, rep in specs:
        profile, judge = cell_paths(results_dir, scenario, arm, rep)
        cells.append(analyze_profile(profile, scenario, arm, rep,
                                     expected_free=EXPECTED_FREE[scenario],
                                     allow_synthetic=allow_synthetic,
                                     judge_path=judge))
    return cells


def render_cell(cell: dict) -> list[str]:
    total = cell["total_ir"]
    fc = cell["free_calls"]
    out = [f"#### {cell['scenario']} {cell['arm']} rep{cell['repeat']} — marker `{cell['marker_fn']}`", "",
           f"- total marker-window Ir (denominator of every share): {total}",
           f"- marker self Ir: {cell['marker_self_ir']}",
           f"- free-symbol function under the marker: {cell['free_fn']}",
           f"- free calls under the marker (explicit calls= denominator; expected P448 free count): {fc}",
           f"- functions in the window (rows below): {len(cell['rows'])}", "",
           "| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |",
           "|---|---|---|---|---|---|"]
    for r in cell["rows"]:
        share = f"{100.0 * r['self_ir'] / total:.4f}% (self Ir {r['self_ir']} / total window Ir {total})"
        inc = str(r["incoming_calls"]) if r["incoming_calls"] is not None else "n/a (no explicit calls= record)"
        if fc:
            spf = f"{r['self_ir'] / fc:.4f} Ir/free call (self Ir {r['self_ir']} / {fc} free calls)"
        else:
            spf = "n/a"
        out.append(f"| {r['object']} | {r['function']} | {r['self_ir']} | {inc} | {share} | {spf} |")
    out.append("")
    return out


def render_block(cells: list[dict]) -> str:
    lines = [BEGIN_MARK, "",
             "# P448 small-free no-flush Callgrind marker-window per-function table (GENERATED — task #448)",
             "",
             f"Generator: `{GENERATOR_REL}` (stdlib only, `python -B -I`, strictly offline). "
             f"Verify byte-exactness with: `{CHECK_CMD}`.",
             "",
             "Units: **Ir = instruction count** (instrumented diag build at scale 1) — NEVER time, "
             "cycles, ns, cache or TLB behavior. Every table lists only functions inside the "
             "marker window (`callgrind_free_<scenario>_interval` toggle-collect window); the "
             "per-cell invariant sum of self Ir over ALL rows == total marker-window Ir is "
             "ASSERTED per cell (tolerance 0). Inclusive Ir is never summed. Percentages and "
             "per-free figures always name their numerator and denominator.", ""]
    if not cells:
        lines += [
            "No committed P448 Callgrind profiles are present under `docs/perf/p448/results/` "
            "(the manual-only slot has not been dispatched; nothing was measured).", "",
            "| scenario | arm | repeat | object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |",
            "|---|---|---:|---|---|---:|---|---|---|",
            "| _no P448 Callgrind profiles_ | — | — | — | — | — | — | — | — |", "",
        ]
    else:
        for scenario in SCENARIOS:
            lines += [f"## Scenario {scenario}", ""]
            for cell in cells:
                if cell["scenario"] == scenario:
                    lines += render_cell(cell)
    lines += [END_MARK, ""]
    return "\n".join(lines)


def csv_rows(cells: list[dict]) -> list[dict]:
    rows = []
    for cell in cells:
        total = cell["total_ir"]
        fc = cell["free_calls"]
        for r in cell["rows"]:
            rows.append({
                "scenario": cell["scenario"],
                "arm": cell["arm"],
                "repeat": cell["repeat"],
                "object": r["object"],
                "function": r["function"],
                "self_ir": r["self_ir"],
                "total_window_ir": total,
                "self_ir_share_pct": f"{100.0 * r['self_ir'] / total:.4f}",
                "incoming_calls": "n/a" if r["incoming_calls"] is None else str(r["incoming_calls"]),
                "free_function": cell["free_fn"] or "n/a",
                "free_calls_under_marker": fc,
                "self_ir_per_free": "n/a" if not fc else f"{r['self_ir'] / fc:.4f}",
            })
    return rows


CSV_FIELDS = ["scenario", "arm", "repeat", "object", "function", "self_ir",
              "total_window_ir", "self_ir_share_pct", "incoming_calls",
              "free_function", "free_calls_under_marker", "self_ir_per_free"]


def write_csv(path: str, cells: list[dict]) -> None:
    rows = csv_rows(cells)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(",".join(CSV_FIELDS) + "\n")
        for row in rows:
            fh.write(",".join(str(row[k]) for k in CSV_FIELDS) + "\n")


def splice_block(report_text: str, block: str) -> str:
    beg = report_text.find(BEGIN_MARK)
    end = report_text.find(END_MARK)
    if beg < 0 or end < 0 or end < beg:
        fail("report is missing the generated-block markers")
    end += len(END_MARK)
    return report_text[:beg] + block.rstrip("\n") + report_text[end:]


SYNTH_TMPL = """# callgrind format
version: 1
creator: {creator}
cmd: {cmd}
positions: line
events: Ir
summary: {total}

ob=(1) synth_obj
fn= main
10 0
cfn= {marker}
calls=1 100
100 {total}
fn= {marker}
100 {marker_ir}
cfn= <g1_wild_judge::enabled::run::Run>::free
calls={free_calls} 200
200 {free_ir}
fn= <g1_wild_judge::enabled::run::Run>::free
200 {free_ir}
"""


def write_synthetic_profile(path: str, scenario: str, arm: str, rep: int,
                            free_calls: int, marker_ir: int = 700,
                            free_ir: int | None = None,
                            total_override: int | None = None) -> int:
    free_ir = free_calls * 2 if free_ir is None else free_ir
    marker = f"callgrind_free_{scenario}_interval"
    total = marker_ir + free_ir if total_override is None else total_override
    cmd = f'"C:\\Program Files\\sefer alloc\\g1_wild_judge.exe" {scenario} {arm} {EXPECTED_SEED} 1'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(SYNTH_TMPL.format(creator=SYNTHETIC_CREATOR, cmd=cmd, marker=marker,
                                   total=total, marker_ir=marker_ir, free_ir=free_ir,
                                   free_calls=free_calls))
    return total


def synthetic_judge_record(scenario: str, arm: str) -> dict:
    expected = EXPECTED_FREE[scenario]
    oracle = None
    if arm == "sefer":
        oracle = {
            "applicable": True,
            "counter_scope": COUNTER_SCOPE,
            "real_flush_calls": 0,
            "real_flush_blocks": 0,
            "diverted_calls": 0,
            "diverted_blocks": 0,
            "flush_events": 0,
            "free_count": expected,
            "expected_free_count": expected,
        }
        overhead = 100
        full_round_outer = 2000 + overhead
    else:
        overhead = None
        full_round_outer = 2000
    return {
        "scenario": scenario,
        "arm": arm,
        "seed": EXPECTED_SEED,
        "scale": EXPECTED_SCALE,
        "ops": EXPECTED_OPS[scenario],
        "checksum": EXPECTED_CHECKSUM[scenario],
        "ns_per_op": 1.0,
        "ns_per_op_raw": 1.0,
        "p448_diagnostic_only": True,
        "p448_no_flush": {
            "mode": MODE,
            "scenario": scenario,
            "exact_object_proto": False,
            "free_window_ns": 1000,
            "full_round_outer_ns": full_round_outer,
            "oracle_overhead_subtracted_ns": overhead,
            "full_round_ns": 2000,
            "ops_in_window": expected,
            "free_count": expected,
            "expected_free_count": expected,
        },
        "p448_oracle": oracle,
    }


def write_synthetic_tree(results_dir: str) -> None:
    for scenario in SCENARIOS:
        for arm in ARMS:
            for rep in REPS:
                profile, judge = cell_paths(results_dir, scenario, arm, rep)
                write_synthetic_profile(profile, scenario, arm, rep, EXPECTED_FREE[scenario])
                with open(judge, "w", encoding="utf-8") as fh:
                    json.dump(synthetic_judge_record(scenario, arm), fh)


def selftest() -> None:
    with tempfile.TemporaryDirectory(prefix="p448_cg_selftest_") as tmp:
        path = os.path.join(tmp, "synthetic.out")
        marker_ir, free_ir, free_calls = 700, 300, 7
        total = marker_ir + free_ir
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(SYNTH_TMPL.format(
                creator=SYNTHETIC_CREATOR,
                cmd='"C:\\Program Files\\sefer alloc\\g1_wild_judge.exe" growmix sefer 1001 1',
                marker="callgrind_free_growmix_interval",
                total=total,
                marker_ir=marker_ir, free_ir=free_ir, free_calls=free_calls))
        cell = analyze_profile(path, "growmix", "sefer", 1, expected_free=free_calls,
                               allow_synthetic=True, require_identity=False)
        if cell["total_ir"] != total or cell["free_calls"] != free_calls or len(cell["rows"]) != 2:
            fail("selftest: synthetic cell math mismatch")
        bad = os.path.join(tmp, "bad.out")
        with open(bad, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(SYNTH_TMPL.format(
                creator=SYNTHETIC_CREATOR,
                cmd='"C:\\Program Files\\sefer alloc\\g1_wild_judge.exe" growmix sefer 1001 1',
                marker="callgrind_free_growmix_interval",
                total=total + 1,
                marker_ir=marker_ir, free_ir=free_ir, free_calls=free_calls))

        def expect_fail(label: str, func, needles: tuple[str, ...]) -> None:
            try:
                func()
            except Fail as exc:
                msg = str(exc)
                for needle in needles:
                    if needle not in msg:
                        fail(
                            f"selftest: {label} failed with unexpected cause "
                            f"{msg!r}; expected {needle!r}"
                        )
                return
            fail(f"selftest: {label} was NOT rejected")

        expect_fail(
            "corrupted self-sum profile",
            lambda: analyze_profile(bad, "growmix", "sefer", 1,
                                    expected_free=free_calls,
                                    allow_synthetic=True, require_identity=False),
            ("self Ir sum", "summary/totals"),
        )
        expect_fail(
            "wrong free-call count",
            lambda: analyze_profile(path, "growmix", "sefer", 1,
                                    expected_free=free_calls + 1,
                                    allow_synthetic=True, require_identity=False),
            ("free_calls_under_marker",),
        )
        # Robust command identity parsing with spaces/Windows paths: the arm
        # comes only from args after the judge executable token, never from
        # path substrings.
        validate_cmd_identity(
            '"C:\\Program Files\\sefer alloc\\g1_wild_judge.exe" growmix sefer 1001 1',
            "growmix", "sefer", "windows path with spaces",
        )
        validate_cmd_identity(
            'C:\\work\\mi\\g1_wild_judge.exe growmix sefer 1001 1',
            "growmix", "sefer", "path segment equals another arm",
        )
        expect_fail(
            "cmd without args rejected (fail closed, no paired-JSON fallback)",
            lambda: validate_cmd_identity(
                'C:\\work\\g1_wild_judge.exe', "growmix", "sefer", "cmd without args"),
            ("no scenario/arm arguments", "does not identify arm", "identity fails closed"),
        )
        expect_fail(
            "cmd without recognizable executable token rejected",
            lambda: validate_cmd_identity(
                'C:\\work\\not_the_judge growmix sefer 1001 1', "growmix", "sefer", "generic exe"),
            ("no recognizable exact g1_wild_judge", "identity fails closed"),
        )
        expect_fail(
            "ambiguous multiple judge executables rejected",
            lambda: validate_cmd_identity(
                'C:\\a\\g1_wild_judge.exe C:\\b\\g1_wild_judge.exe growmix sefer 1001 1',
                "growmix", "sefer", "ambiguous exe"),
            ("ambiguous judge executable",),
        )
        expect_fail(
            "windows path cmd arm mismatch",
            lambda: validate_cmd_identity(
                '"C:\\Program Files\\g1_wild_judge.exe" growmix mi 1001 1',
                "growmix", "sefer", "windows path mismatch"),
            ("profile cmd arm identity", "swapped/relabelled"),
        )
        # Positive full archive: all expected profiles + paired judge JSON.
        tree = os.path.join(tmp, "results")
        write_synthetic_tree(tree)
        cells = collect(tree, allow_synthetic=True)
        if len(cells) != len(SCENARIOS) * len(ARMS) * len(REPS):
            fail("selftest: collect did not return one cell per expected profile")
        # Required synthetic negative: swap/relabel a profile while retaining a
        # valid marker/free count; the paired judge JSON stays arm-correct.
        swapped = os.path.join(tmp, "neg_profiles_swapped")
        shutil.copytree(tree, swapped)
        shutil.copyfile(
            os.path.join(swapped, "growmix", "callgrind_growmix_sefer_rep1.out"),
            os.path.join(swapped, "growmix", "callgrind_growmix_mi_rep1.out"),
        )
        expect_fail(
            "profiles swapped/relabelled with valid marker/counts",
            lambda: collect(swapped, allow_synthetic=True),
            ("profile cmd arm identity", "swapped/relabelled"),
        )
        # Required generic-binary negative: swapped/relabelled .out with valid
        # marker/free counts and only a bare g1_wild_judge cmd: (no args),
        # while the paired judge JSON stays arm-correct. Fail closed on
        # identity rather than deferring to the paired JSON.
        generic = os.path.join(tmp, "neg_generic_binary_cmd")
        shutil.copytree(tree, generic)
        swapped_out = os.path.join(generic, "growmix", "callgrind_growmix_mi_rep1.out")
        shutil.copyfile(
            os.path.join(generic, "growmix", "callgrind_growmix_sefer_rep1.out"),
            swapped_out,
        )
        out_text = read_text(swapped_out)
        generic_cmd = 'cmd: "C:\\Program Files\\sefer alloc\\g1_wild_judge.exe"'
        lines = out_text.splitlines()
        replaced = False
        for idx, line in enumerate(lines):
            if line.strip().startswith("cmd:"):
                lines[idx] = generic_cmd
                replaced = True
                break
        if not replaced:
            fail("selftest: generic binary fixture found no cmd: line to rewrite")
        with open(swapped_out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        expect_fail(
            "generic binary cmd with valid relabelled profile",
            lambda: collect(generic, allow_synthetic=True),
            ("no scenario/arm arguments", "does not identify arm", "identity fails closed"),
        )
        # Paired judge root arm must match the profile filename/label.
        judge_swapped = os.path.join(tmp, "neg_judge_arm_swapped")
        shutil.copytree(tree, judge_swapped)
        shutil.copyfile(
            os.path.join(judge_swapped, "growmix", "judge_p448_cg_growmix_sefer_rep1.json"),
            os.path.join(judge_swapped, "growmix", "judge_p448_cg_growmix_mi_rep1.json"),
        )
        expect_fail(
            "paired judge root arm swapped",
            lambda: collect(judge_swapped, allow_synthetic=True),
            ("paired judge arm", "swapped or relabelled"),
        )
        # Missing paired judge JSON must fail collect (not filename-only trust).
        missing_judge = os.path.join(tmp, "neg_missing_judge")
        shutil.copytree(tree, missing_judge)
        os.remove(os.path.join(missing_judge, "grow64", "judge_p448_cg_grow64_sefer_rep2.json"))
        expect_fail(
            "missing paired judge JSON",
            lambda: collect(missing_judge, allow_synthetic=True),
            ("missing cells/evidence", "judge JSON grow64 sefer rep2"),
        )
        missing_profile = os.path.join(tmp, "neg_missing_profile")
        shutil.copytree(tree, missing_profile)
        os.remove(os.path.join(missing_profile, "growmix", "callgrind_growmix_mi_rep2.out"))
        expect_fail(
            "missing profile with paired judge JSON",
            lambda: collect(missing_profile, allow_synthetic=True),
            ("missing cells/evidence", "profile growmix mi rep2"),
        )
        block = render_block([])
        if "_no P448 Callgrind profiles_" not in block:
            fail("selftest: empty block lacks the no-profiles row")
        doc = f"# doc\n{BEGIN_MARK}\nold\n{END_MARK}\n"
        if splice_block(splice_block(doc, block), block) != splice_block(doc, block):
            fail("selftest: splice idempotence failed")
        block2 = render_block([cell])
        if "7 free calls" not in block2 or "Ir/free call" not in block2:
            fail("selftest: rendered per-free table lacks expected units")
        print("OK: p448_callgrind_function_table selftest passed")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results-dir", default=RESULTS_DIR)
    ap.add_argument("--report", default=REPORT_PATH)
    ap.add_argument("--csv", default=CSV_PATH)
    ap.add_argument("--check-report", metavar="P", default=None)
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            selftest()
            return 0
        cells = collect(args.results_dir)
        block = render_block(cells)
        if args.print:
            sys.stdout.write(block)
            return 0
        if args.check_report:
            if not os.path.isfile(args.check_report):
                fail(f"{args.check_report}: report file missing for --check-report")
            text = read_text(args.check_report)
            beg = text.find(BEGIN_MARK)
            end = text.find(END_MARK)
            if beg < 0 or end < 0 or end < beg:
                fail(f"{args.check_report}: report is missing generated-block markers")
            current = text[beg:end + len(END_MARK)]
            if current != block.rstrip("\n"):
                fail(f"{args.check_report}: generated block differs from current profiles (byte compare failed)")
            return 0
        path = args.report
        if not os.path.isfile(path):
            fail(f"{path}: report file missing")
        text = read_text(path)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(splice_block(text, block))
        if cells:
            write_csv(args.csv, cells)
        return 0
    except Fail as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
