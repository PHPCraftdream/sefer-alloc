#!/usr/bin/env python3
"""P448 (task #448) small-free no-flush slot validator/reducer + selftest.

Stdlib only; run with `python -B -I`. Design:
`docs/perf/P448_SMALL_FREE_NO_FLUSH_DESIGN.md`; slot:
`docs/perf/p448/p448_slot.yml`. NOTHING is measured by this script.

The P448 judge mode (`WJ_P448_NO_FLUSH_DIAG=1`, examples/g1_wild_judge) runs
a bounded free-only batch: grow64 = 16 blocks of the 64 B class; growmix = 16
blocks of each of the 26 existing size classes <= 4096 (416 frees). The
magazine cannot overflow (source proof in the design doc), so every Sefer
window must report `real_flush_calls == 0`, `diverted_calls == 0` and the
expected free count; mi/sys publish an explicit null oracle. Every record
carries the root marker `p448_diagnostic_only: true`, the route identity
`p448_no_flush.exact_object_proto: false`, and the ordinary timing driver
refuses it. The executed free count is the run.ops delta across the marker,
published explicitly as `p448_no_flush.ops_in_window` and also used as
`p448_no_flush.free_count`; the selftest includes the counterfactual where
one free is moved outside the marker while root ops/checksum and the source
vector length are unchanged (must fail). `full_round_ns` is adjusted once
only for Sefer: `full_round_outer_ns - oracle_overhead_subtracted_ns`, where
the measured subtraction covers only the pre-marker magazine observer plus
pre/post window oracle bookkeeping; mi/sys publish a JSON null overhead and
`full_round_ns == full_round_outer_ns`. The per-window counter snapshot
inside the free-window interval is additional Sefer-only diagnostic work
included in `free_window_ns`.

Subcommands:
  reduce --scenario S --records-dir DIR [--report PATH]
      Strict fail-closed validation of ONE scenario job's exact record set
      (20 reps x arms sefer/mi/sys), the exact cyclic rotation journal
      `p448_win_order.txt` (`rep arm1 arm2 arm3`), root/timing/oracle schema,
      independent expected free counts/checksums/ops, and paired statistics
      with the preregistered free-window rule plus the same-run full-round
      dual axis. Prints every per-rep pair with numerator/denominator.
  inject --out FILE --slot-arm A --rep N
      Reads the RAW judge JSON line on stdin (strict duplicate-key rejection),
      refuses to overwrite an existing root `slot_arm`/`rep`, writes the
      injected record; never sed/jq.
  smoke-guard --sefer FILE --mi FILE --sys FILE
      Validates the three smoke records against the exact schema before any
      series runs.
  selftest [WORKDIR] / --selftest
      Synthetic real-shape fixtures in a temp dir and negative controls,
      including the four required controls: (1) nonzero in-window flush,
      (2) shortened window, (3) missing oracle key on mi/sys, (4) arm order
      swapped, plus exact-object-proto route-identity and free-count
      counterfactual negatives. No binaries, no measurements, no repo writes.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
PERF = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PERF, "p427"))

from p427_slot_tools import _print_family, paired_stats, tcrit_975  # noqa: E402

EXPECTED_SCENARIOS = ("grow64", "growmix")
EXPECTED_ARMS = ("sefer", "mi", "sys")
REPS = 20
EXPECTED_SEED = 1001
EXPECTED_SCALE = 1.0
EXPECTED_FREE = {"grow64": 16, "growmix": 416}
EXPECTED_CHECKSUM = {"grow64": 2048, "growmix": 455168}
EXPECTED_OPS = {k: 2 * v for k, v in EXPECTED_FREE.items()}
MODE = "bounded_free_only_no_flush"
COUNTER_SCOPE = "per_marker_window"
BOUND = 1.10
NO_FLUSH_KEYS = (
    "mode",
    "scenario",
    "exact_object_proto",
    "free_window_ns",
    "full_round_outer_ns",
    "oracle_overhead_subtracted_ns",
    "full_round_ns",
    "ops_in_window",
    "free_count",
    "expected_free_count",
)
ORACLE_KEYS = (
    "applicable",
    "counter_scope",
    "real_flush_calls",
    "real_flush_blocks",
    "diverted_calls",
    "diverted_blocks",
    "flush_events",
    "free_count",
    "expected_free_count",
)
FORBIDDEN_P428_KEYS = (
    "free_interval_counters",
    "flush_ablation",
    "free_order_fold",
    "window_split",
    "replay_ns",
    "order_id_digest",
    "phase_deltas",
)
BEGIN = "<!-- P448 RESULTS:BEGIN -->"
END = "<!-- P448 RESULTS:END -->"
JOURNAL = "p448_win_order.txt"


class Fail(Exception):
    pass


def fail(msg: str) -> None:
    raise Fail("p448_slot_tools: " + msg)


def strict_json_loads(text: str, what: str):
    def pairs_hook(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise Fail(f"{what}: duplicate JSON key {key!r}")
            out[key] = value
        return out

    try:
        return json.loads(text, object_pairs_hook=pairs_hook)
    except Fail:
        raise
    except Exception as exc:  # JSONDecodeError, Unicode errors, etc.
        raise Fail(f"{what}: invalid JSON: {exc}") from exc


def _load(path: str, what: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        rec = strict_json_loads(fh.read(), path)
    if not isinstance(rec, dict):
        fail(f"{path}: {what} is not a JSON object")
    return rec


def _int(obj: dict, key: str, where: str, what: str, minimum: int = 0) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        fail(f"{where}: {what}.{key} must be an integer >= {minimum}, got {value!r}")
    return value


def _plain_int(obj: dict, key: str, where: str, minimum: int = 0) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        fail(f"{where}: root {key} must be an integer >= {minimum}, got {value!r}")
    return value


def _finite_positive(value, where: str, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fail(f"{where}: root {key} must be a finite positive number, got {value!r}")
    got = float(value)
    if not math.isfinite(got) or got <= 0.0:
        fail(f"{where}: root {key} must be a finite positive number, got {value!r}")
    return got


def validate_record(rec: dict, where: str) -> dict:
    if rec.get("p448_diagnostic_only") is not True:
        fail(f"{where}: root marker p448_diagnostic_only must be exactly boolean true")
    scenario = rec.get("scenario")
    if scenario not in EXPECTED_SCENARIOS:
        fail(f"{where}: unknown scenario {scenario!r}")
    arm = rec.get("arm")
    if arm not in EXPECTED_ARMS:
        fail(f"{where}: unknown arm {arm!r}")
    for key in FORBIDDEN_P428_KEYS:
        if key in rec:
            fail(f"{where}: P448 record must not carry P428 diagnostic key {key!r}")
    if "slot_arm" not in rec:
        fail(f"{where}: missing injected root slot_arm")
    if rec.get("slot_arm") != arm:
        fail(f"{where}: slot_arm {rec.get('slot_arm')!r} != arm {arm!r}")
    _plain_int(rec, "rep", where)
    seed = _plain_int(rec, "seed", where)
    if seed != EXPECTED_SEED:
        fail(f"{where}: root seed {seed} != pre-registered P448 seed {EXPECTED_SEED}")
    scale = rec.get("scale")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        fail(f"{where}: root scale missing/invalid ({scale!r})")
    if float(scale) != EXPECTED_SCALE:
        fail(f"{where}: root scale {scale!r} != required {EXPECTED_SCALE} (P448 requires scale 1)")
    expected = EXPECTED_FREE[scenario]
    ops = _plain_int(rec, "ops", where)
    if ops != EXPECTED_OPS[scenario]:
        fail(f"{where}: root ops {ops} != independently expected {EXPECTED_OPS[scenario]} (2 * expected free count)")
    checksum = _plain_int(rec, "checksum", where)
    if checksum != EXPECTED_CHECKSUM[scenario]:
        fail(f"{where}: root checksum {checksum} != independently expected {EXPECTED_CHECKSUM[scenario]}")
    _finite_positive(rec.get("ns_per_op"), where, "ns_per_op")
    _finite_positive(rec.get("ns_per_op_raw"), where, "ns_per_op_raw")

    if "p448_no_flush" not in rec:
        fail(f"{where}: missing required root key p448_no_flush")
    nf = rec["p448_no_flush"]
    if not isinstance(nf, dict):
        fail(f"{where}: p448_no_flush must be a JSON object, got {nf!r}")
    if set(nf.keys()) != set(NO_FLUSH_KEYS):
        fail(f"{where}: p448_no_flush keys must be EXACTLY {sorted(NO_FLUSH_KEYS)}, got missing={sorted(set(NO_FLUSH_KEYS)-set(nf))} extra={sorted(set(nf)-set(NO_FLUSH_KEYS))}")
    if nf["mode"] != MODE:
        fail(f"{where}: p448_no_flush.mode {nf['mode']!r} != {MODE!r}")
    if nf["scenario"] != scenario:
        fail(f"{where}: p448_no_flush.scenario {nf['scenario']!r} != root scenario {scenario!r}")
    if nf["exact_object_proto"] is not False:
        fail(f"{where}: p448_no_flush.exact_object_proto must be exactly boolean false (route identity), got {nf['exact_object_proto']!r}")
    free_window_ns = _int(nf, "free_window_ns", where, "p448_no_flush", 1)
    full_round_outer_ns = _int(nf, "full_round_outer_ns", where, "p448_no_flush", 1)
    full_round_ns = _int(nf, "full_round_ns", where, "p448_no_flush", 1)
    if arm in ("mi", "sys"):
        overhead_field = nf.get("oracle_overhead_subtracted_ns")
        if overhead_field is not None:
            fail(f"{where}: {arm} p448_no_flush.oracle_overhead_subtracted_ns must be JSON null (no Sefer observer subtraction), got {overhead_field!r}")
        if full_round_outer_ns != full_round_ns:
            fail(f"{where}: {arm} full_round_outer_ns {full_round_outer_ns} != full_round_ns {full_round_ns} (mi/sys must not be adjusted)")
        overhead_value = None
    else:
        overhead_value = _int(nf, "oracle_overhead_subtracted_ns", where, "p448_no_flush", 0)
        if overhead_value >= full_round_ns:
            fail(
                f"{where}: p448_no_flush.oracle_overhead_subtracted_ns {overhead_value} must be strictly less than adjusted full_round_ns {full_round_ns}"
            )
        if full_round_outer_ns - overhead_value != full_round_ns:
            fail(
                f"{where}: p448_no_flush arithmetic failed: full_round_outer_ns {full_round_outer_ns} - oracle_overhead_subtracted_ns {overhead_value} != full_round_ns {full_round_ns}"
            )
    if free_window_ns > full_round_ns:
        fail(f"{where}: p448_no_flush.free_window_ns {free_window_ns} > full_round_ns {full_round_ns} (adjusted full-round underflow)")
    ops_in_window = _int(nf, "ops_in_window", where, "p448_no_flush", 0)
    if ops_in_window != expected:
        fail(f"{where}: p448_no_flush.ops_in_window {ops_in_window} != independently expected free count {expected} (run.ops delta across the marker)")
    free_count = _int(nf, "free_count", where, "p448_no_flush", 1)
    expected_field = _int(nf, "expected_free_count", where, "p448_no_flush", 1)
    if expected_field != expected:
        fail(f"{where}: p448_no_flush.expected_free_count {expected_field} != independently expected {expected}")
    if free_count != expected:
        fail(f"{where}: p448_no_flush.free_count {free_count} != expected_free_count {expected} (shortened/overlong window)")
    if free_count != ops_in_window:
        fail(f"{where}: p448_no_flush.free_count {free_count} != p448_no_flush.ops_in_window {ops_in_window}")

    if "p448_oracle" not in rec:
        fail(f"{where}: missing required p448_oracle key (must be present on every arm)")
    oracle = rec["p448_oracle"]
    oracle_summary = None
    if arm in ("mi", "sys"):
        if oracle is not None:
            fail(f"{where}: {arm} must publish p448_oracle null, got {oracle!r}")
    else:
        if not isinstance(oracle, dict):
            fail(f"{where}: sefer must publish a p448_oracle object, got {oracle!r}")
        if set(oracle.keys()) != set(ORACLE_KEYS):
            fail(f"{where}: p448_oracle keys must be EXACTLY {sorted(ORACLE_KEYS)}, got missing={sorted(set(ORACLE_KEYS)-set(oracle))} extra={sorted(set(oracle)-set(ORACLE_KEYS))}")
        if oracle["applicable"] is not True:
            fail(f"{where}: p448_oracle.applicable must be true")
        if oracle["counter_scope"] != COUNTER_SCOPE:
            fail(f"{where}: p448_oracle.counter_scope {oracle['counter_scope']!r} != {COUNTER_SCOPE!r}")
        for key in ("real_flush_calls", "real_flush_blocks", "diverted_calls", "diverted_blocks", "flush_events"):
            value = _int(oracle, key, where, "p448_oracle", 0)
            if value != 0:
                fail(f"{where}: p448_oracle.{key} must be 0 (zero in-window flush and divert), got {value}")
        ofree = _int(oracle, "free_count", where, "p448_oracle", 1)
        oexp = _int(oracle, "expected_free_count", where, "p448_oracle", 1)
        if ofree != expected or oexp != expected:
            fail(f"{where}: p448_oracle free counts ({ofree}/{oexp}) != independently expected {expected}")
        if ofree != free_count or oexp != expected_field:
            fail(f"{where}: p448_oracle free counts disagree with p448_no_flush ({free_count}/{expected_field})")
        oracle_summary = {
            "real_flush_calls": 0,
            "diverted_calls": 0,
            "real_flush_blocks": 0,
            "diverted_blocks": 0,
            "flush_events": 0,
        }
    return {
        "scenario": scenario,
        "arm": arm,
        "rep": rec["rep"],
        "seed": seed,
        "scale": float(scale),
        "free_count": free_count,
        "expected_free_count": expected,
        "ops_in_window": ops_in_window,
        "free_window_ns": free_window_ns,
        "full_round_outer_ns": full_round_outer_ns,
        "oracle_overhead_subtracted_ns": overhead_value,
        "full_round_ns": full_round_ns,
        "oracle": oracle_summary,
    }


def read_rotation(directory: str) -> None:
    path = os.path.join(directory, JOURNAL)
    if not os.path.isfile(path):
        fail(f"{directory}: missing rotation journal {JOURNAL}")
    seq = {}
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            parts = raw.split()
            if not parts:
                fail(f"{path}: blank line in rotation journal")
            if len(parts) != 4:
                fail(f"{path}: line {raw.strip()!r} must have EXACTLY 4 tokens `rep arm1 arm2 arm3` (got {len(parts)})")
            rep = parts[0]
            if rep in seq:
                fail(f"{path}: duplicate rep line for rep {rep}")
            seq[rep] = parts[1:]
    want_reps = {str(r) for r in range(1, REPS + 1)}
    missing = sorted(want_reps - set(seq), key=int)
    if missing:
        fail(f"{path}: missing reps (incomplete rotation journal): {missing[:8]}")
    extra = sorted(set(seq) - want_reps, key=int)
    if extra:
        fail(f"{path}: unexpected reps in rotation journal: {extra[:8]}")
    for r in range(1, REPS + 1):
        want = [EXPECTED_ARMS[(r - 1 + k) % len(EXPECTED_ARMS)] for k in range(len(EXPECTED_ARMS))]
        if seq[str(r)] != want:
            fail(f"{path}: rep{r} order {seq[str(r)]} != exact expected cyclic sequence {want} (arm order swapped/mislabeled)")


def expected_names(scenario: str) -> list[str]:
    return [f"rec_p448_{scenario}_{arm}_rep{rep}.json"
            for rep in range(1, REPS + 1) for arm in EXPECTED_ARMS]


def load_job(directory: str, scenario: str) -> list[dict]:
    read_rotation(directory)
    names = expected_names(scenario)
    present = {p.name for p in Path(directory).glob("rec_p448_*.json")}
    missing = [name for name in names if name not in present]
    if missing:
        fail(f"{directory}: missing records for scenario {scenario}: {missing[:8]}...")
    extras = sorted(present - set(names))
    if extras:
        fail(f"{directory}: unexpected/extra P448 records: {extras[:8]}...")
    rows = []
    for rep in range(1, REPS + 1):
        per_rep = {}
        for arm in EXPECTED_ARMS:
            path = os.path.join(directory, f"rec_p448_{scenario}_{arm}_rep{rep}.json")
            rec = _load(path, "P448 judge record")
            row = validate_record(rec, path)
            if row["scenario"] != scenario:
                fail(f"{path}: scenario {row['scenario']!r} != requested {scenario!r}")
            if row["arm"] != arm or row["rep"] != rep:
                fail(f"{path}: arm/rep mismatch: ({row['arm']!r}, {row['rep']!r}) != ({arm!r}, {rep})")
            per_rep[arm] = row
            rows.append(row)
        s = per_rep["sefer"]
        for arm in ("mi", "sys"):
            other = per_rep[arm]
            for field in ("free_count", "expected_free_count"):
                if other[field] != s[field]:
                    fail(f"{directory}: rep{rep} {arm} {field} {other[field]} != sefer {s[field]}")
    return rows


def render_table(rows: list[dict]) -> str:
    header = (
        "| Scenario | Arm | Rep | free_count | expected_free_count | ops_in_window | free_window_ns | full_round_outer_ns | oracle_overhead_subtracted_ns | full_round_ns | real_flush_calls | diverted_calls | oracle |\n"
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n"
    )
    if not rows:
        return header + "| _no P448 records_ | — | — | — | — | — | — | — | — | — | — | — | — |\n"
    body = []
    for r in rows:
        o = r["oracle"]
        if o is None:
            cells = ("null", "null")
            applicable = "null"
        else:
            cells = (str(o["real_flush_calls"]), str(o["diverted_calls"]))
            applicable = "applicable"
        overhead = r["oracle_overhead_subtracted_ns"]
        overhead_cell = "null" if overhead is None else str(overhead)
        body.append(
            f"| {r['scenario']} | {r['arm']} | {r['rep']} | {r['free_count']} | "
            f"{r['expected_free_count']} | {r['ops_in_window']} | {r['free_window_ns']} | "
            f"{r['full_round_outer_ns']} | {overhead_cell} | {r['full_round_ns']} | "
            f"{cells[0]} | {cells[1]} | {applicable} |\n"
        )
    return header + "".join(body)


def splice_block(report_text: str, block: str) -> str:
    beg = report_text.find(BEGIN)
    end = report_text.find(END)
    if beg < 0 or end < 0 or end < beg:
        fail("report is missing the P448 generated-block markers")
    return report_text[: beg + len(BEGIN)] + "\n" + block + report_text[end:]


def write_report(report_path: str, rows: list[dict]) -> None:
    path = Path(report_path)
    text = path.read_text(encoding="utf-8")
    path.write_text(splice_block(text, render_table(rows)), encoding="utf-8")


def print_stats(rows: list[dict], scenario: str) -> None:
    by = {(r["rep"], r["arm"]): r for r in rows}
    reps = list(range(1, REPS + 1))
    print(f"\nP448 scenario {scenario}: units free_window_ns/full_round_ns = ns (nanoseconds); "
          "Ir = instruction count (never time); ratios = UNITLESS; ns = nanoseconds.")
    print(f"oracle: {len(rows)} validated records; every sefer record real_flush_calls=0, "
          "diverted_calls=0, free_count=expected; mi/sys oracle=null.")
    for axis in ("free_window_ns", "full_round_ns"):
        st = paired_stats(
            [by[(r, "sefer")][axis] for r in reps],
            [by[(r, "mi")][axis] for r in reps],
            f"sefer/mi {axis}",
        )
        note = ("PRIMARY free-window axis; preregistered parity reference 1.10"
                if axis == "free_window_ns"
                else "same-run full-round dual axis (fill+shuffle+free); no threshold, reported beside the primary axis")
        _print_family(st, note)
        if axis == "free_window_ns":
            lo, hi = st["ci_lo"], st["ci_hi"]
            if lo > BOUND:
                verdict = (f"INSUFFICIENT: with valid zero-flush/zero-divert oracles, the bounded "
                           f"free-only window does not reach parity (lower 95% CI bound {lo:.6f} > {BOUND})")
            elif hi > BOUND:
                verdict = f"UNKNOWN: the 95% CI [{lo:.6f}, {hi:.6f}] crosses {BOUND}"
            else:
                verdict = (f"PARITY IN THE BOUNDED NO-FLUSH WINDOW ONLY: upper 95% CI bound "
                           f"{hi:.6f} <= {BOUND} — not a product win and not full-scenario parity")
            print(f"  preregistered P448 free-window rule (sefer/mi, reference {BOUND}): {verdict}")
    for pair_name, num_arm, den_arm in (("sefer/sys", "sefer", "sys"), ("mi/sys", "mi", "sys")):
        for axis in ("free_window_ns", "full_round_ns"):
            st = paired_stats(
                [by[(r, num_arm)][axis] for r in reps],
                [by[(r, den_arm)][axis] for r in reps],
                f"{pair_name} {axis} (descriptive, no threshold)",
            )
            _print_family(st, "descriptive; no threshold")
    print("  tcrit(0.975, 19) = %.6f (computed from scratch by p427_slot_tools)" % tcrit_975(REPS - 1))


def reduce_job(directory: str, scenario: str, report: str | None = None) -> list[dict]:
    if scenario not in EXPECTED_SCENARIOS:
        fail(f"unknown scenario {scenario!r}; expected one of {EXPECTED_SCENARIOS}")
    rows = load_job(directory, scenario)
    if report:
        write_report(report, rows)
    print_stats(rows, scenario)
    return rows


def cmd_reduce(args) -> int:
    reduce_job(args.records_dir, args.scenario, args.report)
    return 0


def cmd_inject(args) -> int:
    rec = strict_json_loads(sys.stdin.read(), "raw judge record (stdin)")
    if not isinstance(rec, dict):
        fail("inject: raw judge record is not a JSON object")
    for key, val in (("slot_arm", args.slot_arm), ("rep", args.rep)):
        if key in rec:
            fail(f"inject: raw judge record already carries root key {key!r} ({rec.get(key)!r}); refusing overwrite with {val!r}")
    rec["slot_arm"] = args.slot_arm
    rec["rep"] = args.rep
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return 0


def cmd_smoke_guard(args) -> int:
    checks = [("sefer", args.sefer), ("mi", args.mi), ("sys", args.sys)]
    for arm, path in checks:
        rec = _load(path, "smoke record")
        row = validate_record(rec, path)
        if row["arm"] != arm:
            fail(f"{path}: smoke record arm {row['arm']!r} != expected {arm!r}")
    print("P448 smoke schema guard OK (sefer oracle zero/expected; mi/sys oracle null; marker true)")
    return 0


def _synthetic_record(scenario: str, arm: str, rep: int, **overrides) -> dict:
    expected = EXPECTED_FREE[scenario]
    free_window = overrides.pop("free_window_ns", 1000 + rep * 10 + EXPECTED_ARMS.index(arm))
    full_round = overrides.pop("full_round_ns", 2000 + rep * 20)
    marker = overrides.pop("p448_diagnostic_only", True)
    oracle_override = overrides.pop("oracle", None)
    if arm == "sefer":
        overhead = 100
        full_round_outer = full_round + overhead
    else:
        overhead = None
        full_round_outer = full_round
    no_flush = {
        "mode": MODE,
        "scenario": scenario,
        "exact_object_proto": False,
        "free_window_ns": free_window,
        "full_round_outer_ns": full_round_outer,
        "oracle_overhead_subtracted_ns": overhead,
        "full_round_ns": full_round,
        "ops_in_window": expected,
        "free_count": expected,
        "expected_free_count": expected,
    }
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
    rec = {
        "scenario": scenario,
        "arm": arm,
        "seed": EXPECTED_SEED,
        "scale": EXPECTED_SCALE,
        "ops": EXPECTED_OPS[scenario],
        "checksum": EXPECTED_CHECKSUM[scenario],
        "ns_per_op": float(full_round) / EXPECTED_OPS[scenario],
        "ns_per_op_raw": float(full_round) / EXPECTED_OPS[scenario],
        "p448_no_flush": no_flush,
        "p448_oracle": oracle,
        "p448_diagnostic_only": marker,
        "slot_arm": arm,
        "rep": rep,
    }
    if oracle_override is not None:
        rec["p448_oracle"] = oracle_override
    rec.update(overrides)
    return rec


def _write_job(directory: str, scenario: str) -> None:
    records = {}
    for rep in range(1, REPS + 1):
        for arm in EXPECTED_ARMS:
            records[(arm, rep)] = _synthetic_record(scenario, arm, rep)
    for rep in range(1, REPS + 1):
        for arm in EXPECTED_ARMS:
            path = os.path.join(directory, f"rec_p448_{scenario}_{arm}_rep{rep}.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(records[(arm, rep)], fh)
    lines = []
    for rep in range(1, REPS + 1):
        order = [EXPECTED_ARMS[(rep - 1 + k) % len(EXPECTED_ARMS)] for k in range(len(EXPECTED_ARMS))]
        lines.append(f"{rep} " + " ".join(order))
    with open(os.path.join(directory, JOURNAL), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _expect_fail(fn, label: str, needles: list[str], oks: list[str]) -> None:
    try:
        fn()
    except Fail as exc:
        msg = str(exc)
        for needle in needles:
            if needle not in msg:
                raise AssertionError(f"selftest: {label} failed with unexpected cause {msg!r}; expected {needle!r}")
        oks.append(f"negative control {label}: fail-closed ({needles[0]})")
        return
    raise AssertionError(f"selftest: {label} was unexpectedly accepted")


def run_selftest(workdir: str | None = None) -> int:
    tmp = workdir or tempfile.mkdtemp(prefix="p448_selftest_")
    os.makedirs(tmp, exist_ok=True)
    oks = []
    try:
        for scenario in EXPECTED_SCENARIOS:
            d = os.path.join(tmp, f"positive_{scenario}")
            os.makedirs(d, exist_ok=True)
            _write_job(d, scenario)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rows = reduce_job(d, scenario)
            if len(rows) != REPS * len(EXPECTED_ARMS):
                raise AssertionError("selftest: wrong row count")
            text = buf.getvalue()
            for needle in ("PRIMARY free-window axis", "same-run full-round dual axis", "preregistered P448 free-window rule"):
                if needle not in text:
                    raise AssertionError(f"selftest: reducer output lacks {needle!r}")
            oks.append(f"positive {scenario}: 20 reps x sefer/mi/sys validated; expected free_count={EXPECTED_FREE[scenario]}; free-window + full-round statistics printed")
        base = os.path.join(tmp, "positive_growmix")

        def rec_fail(name: str, arm: str, rep: int, mutation, needles: list[str]) -> None:
            d = os.path.join(tmp, f"neg_{name}")
            shutil.copytree(base, d)
            p = os.path.join(d, f"rec_p448_growmix_{arm}_rep{rep}.json")
            rec = _load(p, "fixture")
            mutation(rec)
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(rec, fh)
            _expect_fail(lambda: reduce_job(d, "growmix"), name, needles, oks)

        # (1) nonzero in-window flush.
        rec_fail("nonzero_in_window_flush", "sefer", 2,
                 lambda r: r["p448_oracle"].__setitem__("real_flush_calls", 1),
                 ["p448_oracle.real_flush_calls must be 0"])
        rec_fail("nonzero_in_window_divert", "sefer", 2,
                 lambda r: r["p448_oracle"].__setitem__("diverted_calls", 1),
                 ["p448_oracle.diverted_calls must be 0"])
        rec_fail("nonzero_flush_blocks", "sefer", 2,
                 lambda r: r["p448_oracle"].__setitem__("real_flush_blocks", 8),
                 ["p448_oracle.real_flush_blocks must be 0"])
        rec_fail("nonzero_flush_events", "sefer", 2,
                 lambda r: r["p448_oracle"].__setitem__("flush_events", 1),
                 ["p448_oracle.flush_events must be 0"])
        # (2) shortened window: one free moved outside the marker while the
        # source vector length, root ops and root checksum remain their
        # correct full-run expected values. The explicit run.ops delta field
        # ops_in_window and free_count are both one less.
        def shorten(r):
            r["p448_no_flush"]["ops_in_window"] = EXPECTED_FREE["growmix"] - 1
            r["p448_no_flush"]["free_count"] = EXPECTED_FREE["growmix"] - 1
            r["p448_oracle"]["free_count"] = EXPECTED_FREE["growmix"] - 1
        rec_fail("shortened_window", "sefer", 3, shorten,
                 ["ops_in_window", "independently expected"])
        rec_fail("free_moved_outside_marker_vector_len_unchanged", "sefer", 3,
                 shorten, ["ops_in_window", "independently expected"])
        rec_fail("ops_in_window_negative", "sefer", 2,
                 lambda r: r["p448_no_flush"].__setitem__("ops_in_window", -1),
                 ["ops_in_window", "integer >= 0"])
        rec_fail("ops_in_window_nonint", "sefer", 2,
                 lambda r: r["p448_no_flush"].__setitem__("ops_in_window", 416.0),
                 ["ops_in_window", "integer >= 0"])
        rec_fail("free_count_one_less", "sefer", 2,
                 lambda r: r["p448_no_flush"].__setitem__("free_count", EXPECTED_FREE["growmix"] - 1),
                 ["free_count", "expected_free_count"])
        rec_fail("shortened_window_ops", "sefer", 3,
                 lambda r: r.__setitem__("ops", EXPECTED_OPS["growmix"] - 2),
                 ["root ops"])
        # (3) missing oracle key on mi/sys.
        rec_fail("missing_oracle_key_mi", "mi", 1,
                 lambda r: r.pop("p448_oracle"), ["missing required p448_oracle key"])
        rec_fail("missing_oracle_key_sys", "sys", 1,
                 lambda r: r.pop("p448_oracle"), ["missing required p448_oracle key"])
        rec_fail("mi_oracle_nonnull", "mi", 1,
                 lambda r: r.__setitem__("p448_oracle", r["p448_no_flush"].copy()),
                 ["mi must publish p448_oracle null"])
        # (4) arm order swapped in the rotation journal.
        d = os.path.join(tmp, "neg_arm_order_swapped")
        shutil.copytree(base, d)
        jp = os.path.join(d, JOURNAL)
        lines = Path(jp).read_text(encoding="utf-8").splitlines()
        parts = lines[0].split()
        parts[1], parts[2] = parts[2], parts[1]
        lines[0] = " ".join(parts)
        Path(jp).write_text("\n".join(lines) + "\n", encoding="utf-8")
        _expect_fail(lambda: reduce_job(d, "growmix"), "arm_order_swapped",
                     ["exact expected cyclic sequence", "arm order swapped"], oks)

        # Additional strict-schema negatives.
        rec_fail("missing_marker", "sefer", 1,
                 lambda r: r.pop("p448_diagnostic_only"), ["p448_diagnostic_only"])
        rec_fail("marker_false", "sefer", 1,
                 lambda r: r.__setitem__("p448_diagnostic_only", False), ["p448_diagnostic_only"])
        rec_fail("missing_no_flush", "sefer", 1,
                 lambda r: r.pop("p448_no_flush"), ["p448_no_flush"])
        rec_fail("missing_oracle_sefer", "sefer", 1,
                 lambda r: r.pop("p448_oracle"), ["missing required p448_oracle key"])
        rec_fail("oracle_null_sefer", "sefer", 1,
                 lambda r: r.__setitem__("p448_oracle", None), ["sefer must publish a p448_oracle object"])
        rec_fail("oracle_applicable_false", "sefer", 1,
                 lambda r: r["p448_oracle"].__setitem__("applicable", False), ["applicable"])
        rec_fail("oracle_scope_wrong", "sefer", 1,
                 lambda r: r["p448_oracle"].__setitem__("counter_scope", "whole_run"), ["counter_scope"])
        rec_fail("no_flush_keys_extra", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("extra", 1), ["p448_no_flush keys must be EXACTLY"])
        rec_fail("no_flush_mode_wrong", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("mode", "other"), ["p448_no_flush.mode"])
        rec_fail("no_flush_scenario_wrong", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("scenario", "grow64"), ["p448_no_flush.scenario"])
        rec_fail("exact_object_proto_true", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("exact_object_proto", True),
                 ["exact_object_proto must be exactly boolean false"])
        rec_fail("exact_object_proto_missing", "sefer", 1,
                 lambda r: r["p448_no_flush"].pop("exact_object_proto"),
                 ["p448_no_flush keys must be EXACTLY"])
        rec_fail("free_window_zero", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("free_window_ns", 0), ["free_window_ns"])
        rec_fail("free_window_gt_full", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("free_window_ns", r["p448_no_flush"]["full_round_ns"] + 1),
                 ["full-round underflow"])
        # One-sided full-round accounting negatives.
        rec_fail("overhead_negative", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", -1),
                 ["oracle_overhead_subtracted_ns", "integer >= 0"])
        rec_fail("overhead_nonint_float", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", 10.5),
                 ["oracle_overhead_subtracted_ns", "integer >= 0"])
        rec_fail("overhead_nonint_bool", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", True),
                 ["oracle_overhead_subtracted_ns", "integer >= 0"])
        rec_fail("overhead_ge_full", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", r["p448_no_flush"]["full_round_ns"]),
                 ["oracle_overhead_subtracted_ns", "strictly less than adjusted full_round_ns"])
        rec_fail("full_round_arithmetic_mismatch", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("full_round_outer_ns", r["p448_no_flush"]["full_round_outer_ns"] + 1),
                 ["arithmetic failed", "full_round_outer_ns"])
        rec_fail("outer_negative", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("full_round_outer_ns", -1),
                 ["full_round_outer_ns", "integer >= 1"])
        rec_fail("mi_overhead_nonnull", "mi", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", 0),
                 ["mi", "oracle_overhead_subtracted_ns must be JSON null"])
        rec_fail("mi_full_round_adjusted", "mi", 1,
                 lambda r: r["p448_no_flush"].__setitem__("full_round_ns", r["p448_no_flush"]["full_round_ns"] - 1),
                 ["mi", "full_round_outer_ns", "must not be adjusted"])
        rec_fail("sys_overhead_nonnull", "sys", 1,
                 lambda r: r["p448_no_flush"].__setitem__("oracle_overhead_subtracted_ns", 0),
                 ["sys", "oracle_overhead_subtracted_ns must be JSON null"])
        rec_fail("missing_ops_in_window", "sefer", 1,
                 lambda r: r["p448_no_flush"].pop("ops_in_window"),
                 ["p448_no_flush keys must be EXACTLY"])
        rec_fail("expected_count_wrong", "sefer", 1,
                 lambda r: r["p448_no_flush"].__setitem__("expected_free_count", 415),
                 ["expected_free_count"])
        rec_fail("wrong_seed", "sefer", 1,
                 lambda r: r.__setitem__("seed", 1002), ["seed"])
        rec_fail("wrong_scale", "sefer", 1,
                 lambda r: r.__setitem__("scale", 0.125), ["scale"])
        rec_fail("wrong_checksum", "sefer", 1,
                 lambda r: r.__setitem__("checksum", 1), ["checksum"])
        rec_fail("wrong_slot_arm", "sefer", 1,
                 lambda r: r.__setitem__("slot_arm", "mi"), ["slot_arm"])
        rec_fail("wrong_rep", "sefer", 1,
                 lambda r: r.__setitem__("rep", 2), ["arm/rep mismatch"])
        rec_fail("p428_key_present", "sefer", 1,
                 lambda r: r.__setitem__("phase_deltas", {"scenario": "growmix", "phases": []}),
                 ["P448 record must not carry P428 diagnostic key"])
        rec_fail("null_ns_per_op", "sefer", 1,
                 lambda r: r.__setitem__("ns_per_op", None), ["ns_per_op"])
        # Strict duplicate JSON key rejection + inject overwrite rejection.
        dup_path = os.path.join(tmp, "dup.json")
        Path(dup_path).write_text('{"a": 1, "a": 2}', encoding="utf-8")
        _expect_fail(lambda: strict_json_loads(Path(dup_path).read_text(encoding="utf-8"), "dup"),
                     "duplicate_json_key", ["duplicate JSON key"], oks)
        old_in = sys.stdin
        try:
            for key, val in (("slot_arm", "sefer"), ("rep", 1)):
                rec = _synthetic_record("growmix", "sefer", 1)
                rec.pop(key, None)
                rec[key] = val
                out_path = os.path.join(tmp, f"inject_bad_{key}.json")
                sys.stdin = io.StringIO(json.dumps(rec))
                _expect_fail(lambda: cmd_inject(argparse.Namespace(out=out_path, slot_arm="sefer", rep=1)),
                             f"inject_existing_{key}", ["already carries root key"], oks)
                if os.path.exists(out_path):
                    raise AssertionError("selftest: inject overwrite wrote a file")
        finally:
            sys.stdin = old_in
        # Smoke guard positive + missing oracle negative.
        smoke = {}
        for arm in EXPECTED_ARMS:
            p = os.path.join(tmp, f"smoke_{arm}.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(_synthetic_record("grow64", arm, 0), fh)
            smoke[arm] = p
        buf = io.StringIO()
        with redirect_stdout(buf):
            cmd_smoke_guard(argparse.Namespace(sefer=smoke["sefer"], mi=smoke["mi"], sys=smoke["sys"]))
        oks.append("positive smoke-guard: sefer/mi/sys records accepted")
        p = os.path.join(tmp, "smoke_mi_bad.json")
        rec = _load(smoke["mi"], "smoke")
        rec.pop("p448_oracle")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        _expect_fail(lambda: cmd_smoke_guard(argparse.Namespace(sefer=smoke["sefer"], mi=p, sys=smoke["sys"])),
                     "smoke_missing_oracle_mi", ["missing required p448_oracle key"], oks)
        # Missing record / extra record / journal negatives.
        d = os.path.join(tmp, "neg_missing_record")
        shutil.copytree(base, d)
        os.remove(os.path.join(d, "rec_p448_growmix_sefer_rep7.json"))
        _expect_fail(lambda: reduce_job(d, "growmix"), "missing_record", ["missing records"], oks)
        d = os.path.join(tmp, "neg_extra_record")
        shutil.copytree(base, d)
        shutil.copyfile(os.path.join(base, "rec_p448_growmix_sefer_rep1.json"),
                        os.path.join(d, "rec_p448_growmix_sefer_rep21.json"))
        _expect_fail(lambda: reduce_job(d, "growmix"), "extra_record", ["unexpected/extra"], oks)
        d = os.path.join(tmp, "neg_journal_dup")
        shutil.copytree(base, d)
        jp = os.path.join(d, JOURNAL)
        lns = Path(jp).read_text(encoding="utf-8").splitlines()
        Path(jp).write_text("\n".join(lns + [lns[0]]) + "\n", encoding="utf-8")
        _expect_fail(lambda: reduce_job(d, "growmix"), "journal_duplicate_rep", ["duplicate rep"], oks)
        # Table splice idempotence on a synthetic report.
        doc = f"# synthetic\n{BEGIN}\nold\n{END}\n"
        once = splice_block(doc, render_table([]))
        twice = splice_block(once, render_table([]))
        if once != twice or "_no P448 records_" not in once:
            raise AssertionError("selftest: splice idempotence/empty table failed")
        if "oracle_overhead_subtracted_ns" not in once or "ops_in_window" not in once:
            raise AssertionError("selftest: results table header missing one-sided adjustment columns")
        oks.append("empty results table + splice idempotence: OK")
        print(f"P448 selftest PASS ({len(oks)} checks; synthetic fixtures only, no measurements, no binaries):")
        for line in oks:
            print(f"  - {line}")
        return 0
    finally:
        if not workdir:
            shutil.rmtree(tmp, ignore_errors=True)


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--selftest":
        workdir = argv[1] if len(argv) > 1 else None
        try:
            return run_selftest(workdir)
        except Fail as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
    ap = argparse.ArgumentParser(description="P448 bounded no-flush slot validator/reducer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reduce", help="validate one job and print statistics")
    r.add_argument("--scenario", required=True)
    r.add_argument("--records-dir", required=True)
    r.add_argument("--report", default=None)
    r.set_defaults(func=cmd_reduce)
    i = sub.add_parser("inject", help="attach slot_arm/rep to a raw judge record")
    i.add_argument("--out", required=True)
    i.add_argument("--slot-arm", required=True)
    i.add_argument("--rep", required=True, type=int)
    i.set_defaults(func=cmd_inject)
    g = sub.add_parser("smoke-guard", help="validate the smoke sefer/mi/sys records")
    g.add_argument("--sefer", required=True)
    g.add_argument("--mi", required=True)
    g.add_argument("--sys", required=True)
    g.set_defaults(func=cmd_smoke_guard)
    s = sub.add_parser("selftest", help="synthetic fixtures + negative controls")
    s.add_argument("workdir", nargs="?", default=None)
    s.set_defaults(func=lambda a: run_selftest(a.workdir))
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except Fail as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
