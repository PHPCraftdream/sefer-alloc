#!/usr/bin/env python3
"""P419 slot record validator (task #388 carve-first flag; DRAFT).

STATUS: the `carve-first` feature, the `sefer_carve0` / `sefer_carve1` judge
arms and their fail-closed activation oracle
(`examples/g1_wild_judge/carve_first_diag.rs`) are implemented, but NO P419
measurement or slot dispatch has been performed. This validator has never
run on real P419 records: P410/P381 records CANNOT qualify under the P419
schema (different arms/shape), and this validator deliberately fails them
closed instead of relaxing the P419 arms to force a false positive.

P419 §6 two-binary/four-arm schema (the required arms, keyed on the
`(binary_mode, arm)` pair — the feature-off `sefer` baseline must be
distinctly identifiable from any feature-on run even though the arm NAME is
shared):

- (feature_off, sefer)       — feature-off judge binary, `sefer` baseline
- (feature_on, sefer_carve0) — feature-on binary, explicit FALSE arm
- (feature_on, sefer_carve1) — feature-on binary, TRUE arm
- (feature_on, mi)           — mimalloc control on the feature-on binary

P419 record schema (keys the instrumented judge actually emits on the slot's
`production internals bench-internals alloc-decommit` [+ `carve-first`]
builds, per `examples/g1_wild_judge/enabled.rs` and `carve_first_diag.rs`):

- root: `rep` (injected by the capture pipeline), `scenario`, `arm`,
  `binary_mode` ("feature_off" / "feature_on" — build identity; must be
  consistent with the required pair), `ns_per_op` > 0, `peak_rss` > 0,
  `checksum` (present on real G1 judge records), `ops` > 0.
- `carve_first_requested` / `carve_first_resolved` on EVERY record: the
  judge's printed requested and resolved carve-first readback. Values (both
  equal) for `sefer`/`sefer_carve0`/`sefer_carve1` on the feature-on binary;
  JSON nulls (n/a) for `mi` and for every arm of the feature-off binary.
  Any requested/resolved mismatch fails the record, fail closed.
- EVERY record carries the bench-internals `realloc_counters` object with a
  positive timed-region `realloc_wall_ns` (times are INSTRUMENTED and are
  not production-speed claims — P419 design §6).
- ONLY (feature_on, sefer_carve1) additionally carries the
  `carve_first_counters` object with the six counter keys (numeric deltas
  under carve-first + bench-internals), `carve_first_counter_scope` and
  `carve_first_instrumentation`. Activation oracle, enforced fail-closed
  BOTH in-process by the judge (exit code 2 BEFORE any JSON) and here: on
  every SMALL scenario (`grow64`/`growmix`/`regrow`/`wild`/`phase`) the
  timed-window delta `carve_first_blocks_before_first_discovery` must be > 0.
  Guard scenarios (`large`, `vecgrow`) impose NO activation requirement
  (the mechanism is not oracle-covered there; the delta may legitimately be
  0). A nonzero attempt with fallback alone is NOT qualification.

CHECK ORDER: per-record structural checks first, then the REQUIRED-ARM
coverage check, then the total-count check, and only then the per-rep
CHECKSUM-CONSISTENCY check (all four required arms of each repetition must
carry the SAME checksum — they judge one identical work run, rotated across
arms) — so a run missing a required arm reports the missing-arm reason, not
merely a record-count mismatch, and a checksum divergence is only judged
after every required arm is present.

Standalone use (no cargo, no measurements):
  python3 -B -I docs/perf/p419/p419_slot_validator.py RAW.jsonl SCENARIO KIND REPS
KIND is "small" (grow64/growmix/regrow/wild/phase) or "guard"
(large/vecgrow); both use 12 paired repetitions x 4 required arms rotated on
ONE host (the two judge binaries alternate by arm).
"""

import json
import sys

# Required arms as (binary_mode, arm) pairs — the P419 §6 two-binary
# four-arm comparison.
ARMS = [
    ("feature_off", "sefer"),
    ("feature_on", "sefer_carve0"),
    ("feature_on", "sefer_carve1"),
    ("feature_on", "mi"),
]
ARM_NAMES = ["sefer", "sefer_carve0", "sefer_carve1", "mi"]
BINARY_MODES = ["feature_off", "feature_on"]
SMALL_SCENARIOS = {"grow64", "growmix", "regrow", "wild", "phase"}
GUARD_SCENARIOS = {"large", "vecgrow"}
REPS_DEFAULT = 12

CARVE_COUNTERS = [
    "carve_first_attempts",
    "carve_first_issues",
    "carve_first_blocks_before_first_discovery",
    "carve_first_rescue_fallbacks",
    "carve_first_rollbacks",
    "carve_first_config_conflicts",
]
CARVE_SCOPE = "process_wide_delta_window_timer_start_to_stop"
CARVE_INSTR_ON = "bench_internals_on_times_include_overhead"
# Requested carve-first value per arm on the feature-on binary; None = n/a.
REQUESTED = {"sefer": False, "sefer_carve0": False, "sefer_carve1": True}


def _die(msg):
    sys.exit(f"p419 validation: {msg}")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(raw_path, scenario, kind, reps=REPS_DEFAULT):
    reps = int(reps)
    if kind == "small":
        scenarios = SMALL_SCENARIOS
    elif kind == "guard":
        scenarios = GUARD_SCENARIOS
    else:
        _die(f"unknown kind {kind!r}")
    if scenario not in scenarios:
        _die(f"unknown scenario {scenario!r} for kind {kind}")
    total = reps * len(ARMS)

    with open(raw_path, encoding="utf-8") as f:
        recs = [json.loads(ln) for ln in f if ln.strip()]

    # Per-record structural checks (build identity, identity fields, timing).
    by = {}
    for r in recs:
        rep = r.get("rep")
        arm = r.get("arm")
        mode = r.get("binary_mode")
        if (rep, mode, arm) in by:
            _die(f"duplicate record rep={rep} binary_mode={mode!r} arm={arm!r}")
        if not isinstance(rep, int) or not 1 <= rep <= reps:
            _die(f"bad rep field: {rep!r}")
        if not isinstance(mode, str) or mode not in BINARY_MODES:
            _die(f"rep={rep} arm={arm!r}: bad binary_mode (build identity): {mode!r} "
                 f"(expected one of {BINARY_MODES})")
        if (mode, arm) not in ARMS:
            _die(f"rep={rep}: (binary_mode, arm) pair ({mode!r}, {arm!r}) is not a required "
                 f"P419 arm; required arms are {ARMS}")
        if r.get("scenario") != scenario:
            _die(f"rep={rep} arm={arm}: bad scenario field: {r.get('scenario')!r}")
        for k in ("ns_per_op", "peak_rss"):
            v = r.get(k)
            if not _num(v) or v <= 0:
                _die(f"rep={rep} arm={arm}: {k} must be a positive number, got {v!r}")
        if not _num(r.get("ops")) or r.get("ops") <= 0:
            _die(f"rep={rep} arm={arm}: ops must be a positive number")
        if r.get("checksum") is None:
            _die(f"rep={rep} arm={arm}: missing checksum (real G1 judge records carry one)")
        # Bench-internals build appends realloc_counters to EVERY arm/binary.
        rc = r.get("realloc_counters")
        if not isinstance(rc, dict):
            _die(f"rep={rep} arm={arm}: missing realloc_counters (bench-internals build)")
        wall = rc.get("realloc_wall_ns")
        if not _num(wall) or wall <= 0:
            _die(f"rep={rep} arm={arm}: realloc_wall_ns must be a positive number, got {wall!r}")
        by[(rep, mode, arm)] = r

    # REQUIRED-ARM coverage BEFORE the total-count check: a run missing a
    # required arm reports the missing-arm reason, never a bare count.
    for rep in range(1, reps + 1):
        for mode, arm in ARMS:
            if (rep, mode, arm) not in by:
                _die(f"missing required arm: rep={rep} binary_mode={mode} arm={arm}")
    if len(recs) != total:
        _die(f"expected exactly {total} records ({reps} reps x {len(ARMS)} required arms), got {len(recs)}")

    # CHECKSUM CONSISTENCY (only AFTER required-arm coverage succeeded): the
    # four required arms of one repetition are rotations of ONE identical
    # work run, so the judge's checksum must be the same across all of them.
    for rep in range(1, reps + 1):
        cks = {by[(rep, mode, arm)].get("checksum") for mode, arm in ARMS}
        if len(cks) != 1:
            _die(f"rep={rep}: checksum must be identical across all four required arms, "
                 f"got {sorted(repr(c) for c in cks)}")

    # Requested/resolved readback + carve telemetry + activation oracle.
    for (rep, mode, arm), r in by.items():
        _validate_readback(r, rep, mode, arm)
        _validate_carve(r, rep, mode, arm, scenario, kind)
    print(f"validation ok: {total} records, kind={kind} scenario={scenario}, "
          f"required arms={ARMS} (two-binary four-arm), all reps present, "
          f"requested/resolved readback consistent, activation oracle passed")


def _validate_readback(r, rep, mode, arm):
    """Requested/resolved carve-first readback: values (equal) for the
    feature-on sefer-config arms, nulls (n/a) for mi and the feature-off
    binary; any mismatch fails closed."""
    req = r.get("carve_first_requested")
    res = r.get("carve_first_resolved")
    if mode == "feature_on" and arm in REQUESTED:
        want = REQUESTED[arm]
        if req is not want or res is not want:
            _die(f"rep={rep} arm={arm}: carve_first_requested/resolved must both be "
                 f"{want} on the {mode} binary, got requested={req!r} resolved={res!r}")
    else:
        # feature-off binary (every arm) and feature-on mi: n/a.
        if req is not None or res is not None:
            _die(f"rep={rep} arm={arm}: carve_first_requested/resolved must be null (n/a) "
                 f"on the {mode} binary, got requested={req!r} resolved={res!r}")
        if r.get("carve_first_readback_scope") != "not_applicable_binary_or_arm":
            _die(f"rep={rep} arm={arm}: bad carve_first_readback_scope: "
                 f"{r.get('carve_first_readback_scope')!r}")


def _validate_carve(r, rep, mode, arm, scenario, kind):
    cf = r.get("carve_first_counters")
    if not (mode == "feature_on" and arm == "sefer_carve1"):
        # ONLY the feature-on TRUE arm carries the carve counter block.
        if cf is not None:
            _die(f"rep={rep} arm={arm}: must NOT carry carve_first_counters")
        return
    if not isinstance(cf, dict):
        _die(f"rep={rep} arm=sefer_carve1: missing carve_first_counters")
    for k in CARVE_COUNTERS:
        v = cf.get(k)
        if not _num(v) or v < 0:
            _die(f"rep={rep}: carve_first_counters.{k} must be a nonnegative number, got {v!r}")
    if cf.get("carve_first_counter_scope") != CARVE_SCOPE:
        _die(f"rep={rep}: bad carve_first_counter_scope: {cf.get('carve_first_counter_scope')!r}")
    if cf.get("carve_first_instrumentation") != CARVE_INSTR_ON:
        _die(f"rep={rep}: carve-first timing must be the instrumented bench-internals build "
             f"({CARVE_INSTR_ON}), got {cf.get('carve_first_instrumentation')!r}")
    # Activation oracle (small scenarios only; guard scenarios exempt).
    if kind == "small":
        blocks = cf["carve_first_blocks_before_first_discovery"]
        if blocks <= 0:
            _die(f"rep={rep}: sefer_carve1 activation oracle: "
                 f"carve_first_blocks_before_first_discovery must be > 0 on scenario {scenario}, got {blocks}")


if __name__ == "__main__":
    validate(*sys.argv[1:])
