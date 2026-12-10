#!/usr/bin/env python3
"""P410 slot record validator (task #364 draft; task #410 software implemented).

STATUS: the P410 knob (`LargeCacheConfig::huge_page_realloc_min_bytes`) and
the judge `sefer_rmmin1` arm are implemented, but NO measurement or slot
dispatch has been performed; this validator has only ever run on synthetic
fixture data (docs/perf/p410/fixture/), not on P410 records.

Keys validated are the ACTUAL keys carried by bench-internals judge output:
`examples/g1_wild_judge/enabled.rs` appends a `realloc_counters` JSON object
(with `realloc_wall_ns` from the timed region) to EVERY arm of EVERY scenario
whenever it is built with `production internals bench-internals alloc-decommit`
— and the P410 guard jobs use exactly that build — so guard records REQUIRE the
bench-internals `realloc_counters` object (a positive `realloc_wall_ns` plus
the explicit counter keys the compiled template always emits). There is no
legacy fallback: every record, timing and guard, must carry the block.

There is NO root `elapsed_ns` key on any committed record (the P405 run-2
defect required one and all three jobs failed validation). This validator
deliberately keys on the real fields only.

Standalone use (no cargo, no measurements):
  python3 docs/perf/p410/p410_slot_validator.py RAW.jsonl SCENARIO KIND REPS
KIND is "timing" (40 reps, arms sefer/sefer_rmmin1/sefer_rm1/mi) or "guard"
(10 reps, arms sefer/sefer_rmmin1/mi).
"""

import json
import sys

TIMING_ARMS = ["sefer", "sefer_rmmin1", "sefer_rm1", "mi"]
GUARD_ARMS = ["sefer", "sefer_rmmin1", "mi"]
GUARD_SCENARIOS = {"large", "large_dense", "wild", "phase", "vecgrow"}
TIMING_SCENARIOS = {"realloc_x2_cold", "realloc_x2_warm", "realloc_x1p25"}

# Counter keys always required in realloc_counters (compiled template emits
# every key explicitly; a missing key is a schema violation).
COUNTERS = [
    "realloc_calls", "realloc_inplace", "realloc_move_dest_small",
    "realloc_move_dest_large_realloc_move", "realloc_move_dest_large_alloc",
    "realloc_move_bytes", "realloc_move_origin_realloc_move",
    "realloc_move_origin_alloc",
]


def _die(msg):
    sys.exit(f"p410 validation: {msg}")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _pos_num(v):
    return _num(v) and v > 0


def validate(raw_path, scenario, kind, reps):
    reps = int(reps)
    if kind == "timing":
        arms, scenarios = TIMING_ARMS, TIMING_SCENARIOS
    elif kind == "guard":
        arms, scenarios = GUARD_ARMS, GUARD_SCENARIOS
    else:
        _die(f"unknown kind {kind!r}")
    if scenario not in scenarios:
        _die(f"unknown scenario {scenario!r} for kind {kind}")
    total = reps * len(arms)

    with open(raw_path, encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]
    if len(recs) != total:
        _die(f"expected exactly {total} records, got {len(recs)}")

    by = {}
    for r in recs:
        key = (r.get("rep"), r.get("arm"))
        if key in by:
            _die(f"duplicate record rep={key[0]} arm={key[1]}")
        by[key] = r
        if not isinstance(r.get("rep"), int) or not 1 <= r["rep"] <= reps:
            _die(f"bad rep field: {r.get('rep')!r}")
        if r.get("arm") not in arms:
            _die(f"bad arm field: {r.get('arm')!r}")
        if r.get("scenario") != scenario:
            _die(f"bad scenario field: {r.get('scenario')!r}")
        # REAL keys only (see module docstring): no root elapsed_ns exists.
        # Both timing and guard scenarios carry root ns_per_op/peak_rss AND
        # the realloc_counters block: g1_wild_judge appends realloc_counters
        # to every arm/scenario on the bench-internals build, so its absence
        # is always a schema violation.
        for k in ("ns_per_op", "peak_rss"):
            v = r.get(k)
            if not _num(v) or v < 0:
                _die(f"rep={r['rep']} arm={r['arm']}: {k} must be a nonnegative number, got {v!r}")
        if r["ns_per_op"] <= 0:
            _die(f"rep={r['rep']} arm={r['arm']}: ns_per_op must be positive")
        if r["peak_rss"] <= 0:
            _die(f"rep={r['rep']} arm={r['arm']}: peak_rss must be positive")
        rc = r.get("realloc_counters")
        if kind == "timing":
            if not isinstance(rc, dict):
                _die(f"rep={r['rep']} arm={r['arm']}: missing realloc_counters")
            # The timed-region timer lives INSIDE realloc_counters.
            wall = rc.get("realloc_wall_ns")
            if not _pos_num(wall):
                _die(f"rep={r['rep']} arm={r['arm']}: realloc_wall_ns must be a positive number, got {wall!r}")
            for k in COUNTERS + ["realloc_advice_attempts", "realloc_advice_applicable", "realloc_counter_scope", "realloc_instrumentation"]:
                if k not in rc:
                    _die(f"rep={r['rep']}: missing required key realloc_counters.{k}")
            _validate_counters(r, rc, scenario)
        else:
            # Guard (bench-internals build, e.g. `production internals
            # bench-internals alloc-decommit`): g1_wild_judge appends
            # realloc_counters to EVERY scenario unconditionally (real G1
            # judge records carry a root checksum too, so that is not a
            # distinguishable legacy shape), so REQUIRE the block.
            if not isinstance(rc, dict):
                _die(f"rep={r['rep']} arm={r['arm']}: missing realloc_counters")
            # The timed-region timer lives INSIDE realloc_counters.
            wall = rc.get("realloc_wall_ns")
            if not _pos_num(wall):
                _die(f"rep={r['rep']} arm={r['arm']}: realloc_wall_ns must be a positive number, got {wall!r}")
            for k in COUNTERS + ["realloc_advice_attempts", "realloc_advice_applicable", "realloc_counter_scope", "realloc_instrumentation"]:
                if k not in rc:
                    _die(f"rep={r['rep']}: missing required key realloc_counters.{k}")
            # Field-type validation only: no workload-specific advice-activation
            # oracle on guard records (advice may legitimately not activate).
            _validate_counter_types(r, rc)
    for rep in range(1, reps + 1):
        for arm in arms:
            if (rep, arm) not in by:
                _die(f"missing record rep={rep} arm={arm}")
    print(f"validation ok: {total} records, kind={kind} scenario={scenario}, "
          f"all arms/reps present, oracle passed")


def _validate_counter_types(r, rc):
    """Field-type checks shared by timing and guard records."""
    if r["arm"] == "mi":
        # mi carries no Sefer counters: every counter field except
        # realloc_wall_ns must be null (same bench-internals record
        # template as every other arm), applicable false.
        for k in COUNTERS + ["realloc_advice_attempts"]:
            if rc[k] is not None:
                _die(f"rep={r['rep']}: mi record must have {k} null")
        if rc["realloc_advice_applicable"] is not False:
            _die(f"rep={r['rep']}: mi record must have realloc_advice_applicable false")
        return
    # Sefer arms: the eight call/move counters always numeric >= 0.
    for k in COUNTERS:
        v = rc[k]
        if not _num(v) or v < 0:
            _die(f"rep={r['rep']}: realloc_counters.{k} must be a nonnegative number, got {v!r}")
    attempts = rc["realloc_advice_attempts"]
    if attempts is not None and (not _num(attempts) or attempts < 0):
        _die(f"rep={r['rep']}: realloc_advice_attempts must be null or a nonnegative number, got {attempts!r}")
    if not isinstance(rc["realloc_advice_applicable"], bool):
        _die(f"rep={r['rep']}: realloc_advice_applicable must be boolean")


def _validate_counters(r, rc, scenario):
    _validate_counter_types(r, rc)
    if r["arm"] == "mi":
        return
    # Deterministic oracle (host-independent counters), from P366,
    # held on all 360 committed P405 records.
    moves = (rc["realloc_move_dest_small"]
             + rc["realloc_move_dest_large_realloc_move"]
             + rc["realloc_move_dest_large_alloc"])
    if scenario in ("realloc_x2_cold", "realloc_x2_warm"):
        expect = {"realloc_calls": 16, "realloc_inplace": 3,
                  "realloc_move_dest_small": 11,
                  "realloc_move_dest_large_realloc_move": 2,
                  "realloc_move_bytes": 2359232}
        expect_moves = 13
    else:  # realloc_x1p25
        expect = {"realloc_calls": 32, "realloc_inplace": 0,
                  "realloc_move_dest_small": 32,
                  "realloc_move_dest_large_realloc_move": 0,
                  "realloc_move_bytes": 384352}
        expect_moves = 32
    for k, want in expect.items():
        if rc[k] != want:
            _die(f"rep={r['rep']} oracle mismatch: {k}={rc[k]} want {want}")
    if moves != expect_moves:
        _die(f"rep={r['rep']} oracle mismatch: total moves={moves} want {expect_moves}")
    # Advice-attempt oracle (P366/P405 shape; rmmin/rm1 arms may
    # activate exactly once per x2 chain).
    advice_arms = {"sefer_rm1", "sefer_rmmin1"}
    if r["arm"] in advice_arms and scenario in ("realloc_x2_cold", "realloc_x2_warm"):
        if rc["realloc_advice_applicable"] is not True or rc["realloc_advice_attempts"] != 1:
            _die(f"rep={r['rep']}: {r['arm']} x2 oracle expects applicable advice with exactly 1 attempt")
    else:
        if rc["realloc_advice_applicable"] is not False:
            _die(f"rep={r['rep']} arm={r['arm']}: realloc_advice_applicable must be false for {scenario}")
        if r["arm"] in advice_arms and scenario == "realloc_x1p25":
            if rc["realloc_advice_attempts"] != 0:
                _die(f"rep={r['rep']}: {r['arm']} x1p25 oracle expects realloc_advice_attempts exactly 0")
        elif rc["realloc_advice_attempts"] is not None:
            _die(f"rep={r['rep']} arm={r['arm']}: realloc_advice_attempts must be null on ordinary sefer")


if __name__ == "__main__":
    validate(*sys.argv[1:])
