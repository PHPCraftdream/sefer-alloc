#!/usr/bin/env python3
"""P496 (task #436) route-outcome reducer and self-test — stdlib only.

Input: judge JSON records (one JSON object per file) that carry the
`p496_route` object emitted by `examples/g1_wild_judge` under the separate
P496 diagnostic mode, plus the ROOT marker `"p496_diagnostic_only":true` that
the judge appends on EVERY arm (sefer/mi/sys). Every targeted scenario is
measured at BOTH scales
(`1` and `0.125`) with the single pre-registered seed `1001` in every call.
The reducer validates the pre-registered oracle (pinning the root seed to
`1001` and computing expected counts from that independent constant, never
from the record's seed field), the grow64 memo-miss contrast, the mandatory
root diagnostic marker, and — fail closed — that the exact scenario x scale
matrix is present (each `(scenario, arm, scale)` exactly once, no gaps, no
duplicates, and every record carries an expected scale). It then splices the four-outcome Markdown
table (with a Scale column) into the generated block of
`docs/perf/p496/P496_ROUTE_OUTCOMES.md`.

No measured number is ever invented. `reduce` fails closed on an incomplete
matrix instead of emitting a zero row; `render_table([])` still yields an
explicit "no records" placeholder for documentation/tests.

Run:
  python3 -B -I docs/perf/p496/p496_slot_tools.py --selftest
  python3 -B -I docs/perf/p496/p496_slot_tools.py reduce \
      --records-dir . --report docs/perf/p496/P496_ROUTE_OUTCOMES.md
"""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

# Conservative grow64 memo-miss contrast: memo_misses / free_count must stay
# at or below 1/1000 (0.1%). Anchor: the observed P494 lane population was
# 35 entries per 2_097_152 frees (~1 / 59_918), so this bound is deliberately
# about sixty times looser than the observation: it does not trip on ordinary
# lane behaviour, but a memo-locality collapse still fails closed.
GROW64_MEMO_MISS_NUM = 1
GROW64_MEMO_MISS_DEN = 1000

# The pre-registered measurement matrix: each targeted scenario at BOTH
# scales, for all three arms (sefer observes; mi/sys publish null). The
# reducer refuses any record set that does not match this exactly.
EXPECTED_SCENARIOS = ("grow64", "growmix")
EXPECTED_SCALES = (1.0, 0.125)
EXPECTED_ARMS = ("sefer", "mi", "sys")
# The slot runs the judge with seed 1001 in every call. This is the independent
# oracle seed: a record's root `seed` must equal it, and expected counts are
# never computed from the record-supplied seed.
EXPECTED_SEED = 1001
RECORD_GLOB = "rec_p496_*.json"

GIB = 1 << 30
U64_MAX = (1 << 64) - 1
GROW64_BLOCK_BYTES = 64
GROWMIX_LOG_LO = 16
GROWMIX_LOG_HI = 4096

# Independent expected block/free count per (scenario, seed, scale); a single
# record set repeats the same scenario/seed/scale across all three arms, so
# growmix's deterministic RNG replay is simulated at most once per cell.
_EXPECTED_FREE_CACHE = {}

BEGIN = "<!-- P496 ROUTE OUTCOMES:BEGIN -->"
END = "<!-- P496 ROUTE OUTCOMES:END -->"

OUTCOME_KEYS = ("own_only", "bank_only", "both", "neither")
COUNT_KEYS = (
    "free_count",
    "probes",
    "memo_hits",
    "memo_misses",
    "observer_none",
) + OUTCOME_KEYS


class RecordError(ValueError):
    """A record violates the pre-registered P496 contract."""


def _scale_field(obj, where):
    """Return the canonical expected scale, or fail closed."""
    value = obj.get("scale")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RecordError("%s: scale must be a number" % where)
    try:
        got = float(value)
    except (OverflowError, ValueError) as exc:
        raise RecordError("%s: scale is not convertible to a finite float" % where) from exc
    if not math.isfinite(got):
        raise RecordError("%s: scale must be finite" % where)
    for expected in EXPECTED_SCALES:
        if got == expected:
            return expected
    raise RecordError(
        "%s: scale %r is not one of %s" % (where, value, EXPECTED_SCALES)
    )


def _int_field(obj, key, where):
    value = obj.get(key)
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 0
        or value > U64_MAX
    ):
        raise RecordError(
            "%s: %s must be a nonnegative u64 integer" % (where, key)
        )
    return value


def _simulate_growmix_free_count(seed, scale):
    """Replay the Rust growmix fill generator independently of the record."""
    x = (seed | 1) & U64_MAX
    live = 0
    target = float(GIB) * scale
    count = 0
    log_lo = math.log(GROWMIX_LOG_LO)
    log_hi = math.log(GROWMIX_LOG_HI)
    while float(live) < target:
        x ^= x >> 12
        x &= U64_MAX
        x ^= (x << 25) & U64_MAX
        x &= U64_MAX
        x ^= x >> 27
        x &= U64_MAX
        out = (x * 0x2545F4914F6CDD1D) & U64_MAX
        u = (out >> 11) / float(1 << 53)
        size = int(math.exp(log_lo + (log_hi - log_lo) * u))
        if size < GROWMIX_LOG_LO:
            size = GROWMIX_LOG_LO
        elif size > GROWMIX_LOG_HI:
            size = GROWMIX_LOG_HI
        live += size
        count += 1
    return count


def expected_free_count(scenario, seed, scale):
    """Return the scenario/scale expected free count from seed, not record fields.

    Slot validation must call this with the independent pre-registered
    EXPECTED_SEED constant, never with the seed carried by a record.
    """
    if scenario not in EXPECTED_SCENARIOS:
        raise RecordError("expected_free_count: unsupported scenario %r" % (scenario,))
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        raise RecordError("expected_free_count: scale must be a number")
    try:
        scale = float(scale)
    except (OverflowError, ValueError) as exc:
        raise RecordError("expected_free_count: scale is not convertible") from exc
    if not math.isfinite(scale) or scale not in EXPECTED_SCALES:
        raise RecordError("expected_free_count: unsupported scale %r" % (scale,))
    if (
        isinstance(seed, bool)
        or not isinstance(seed, int)
        or seed < 0
        or seed > U64_MAX
    ):
        raise RecordError("expected_free_count: seed must be a u64 integer")
    key = (scenario, seed, scale)
    cached = _EXPECTED_FREE_CACHE.get(key)
    if cached is not None:
        return cached
    if scenario == "grow64":
        count = int((float(GIB) * scale) / GROW64_BLOCK_BYTES)
    else:
        count = _simulate_growmix_free_count(seed, scale)
    _EXPECTED_FREE_CACHE[key] = count
    return count


def validate_record(record, where):
    """Validate one judge record.

    Returns a normalized dict always carrying `scenario`, `arm` and the
    canonical `scale`; Sefer records also carry the validated counts. N/A arms
    (mi/sys) return a count-free dict so coverage can still check their scale.
    """
    if not isinstance(record, dict):
        raise RecordError("%s: record must be a JSON object" % where)
    scenario = record.get("scenario")
    arm = record.get("arm")
    if scenario not in EXPECTED_SCENARIOS:
        raise RecordError("%s: scenario must be grow64/growmix" % where)
    if arm not in EXPECTED_ARMS:
        raise RecordError("%s: unexpected arm %r" % (where, arm))
    scale = _scale_field(record, where)
    # The root diagnostic marker is mandatory on EVERY arm, and must be the
    # exact boolean `true`: an absent/`false`/`1`/`"true"`/`null` marker fails
    # closed. This is the marker the ordinary G1 timing judge refuses, so the
    # P496 reducer can never accept a row an ordinary timing consumer would.
    if "p496_diagnostic_only" not in record:
        raise RecordError(
            "%s: missing required root marker p496_diagnostic_only (must be "
            "exactly true on every arm)" % where
        )
    if record["p496_diagnostic_only"] is not True:
        raise RecordError(
            "%s: p496_diagnostic_only must be exactly boolean true (got %r)"
            % (where, record["p496_diagnostic_only"])
        )
    if "p496_route" not in record:
        raise RecordError(
            "%s: missing required p496_route key (must be present on every arm)"
            % where
        )
    seed = _int_field(record, "seed", where)
    if seed != EXPECTED_SEED:
        raise RecordError(
            "%s: root seed (%d) != pre-registered P496 slot seed (%d)"
            % (where, seed, EXPECTED_SEED)
        )
    expected = expected_free_count(scenario, EXPECTED_SEED, scale)
    route = record["p496_route"]
    if arm in ("mi", "sys"):
        if route is not None:
            raise RecordError("%s: mi/sys must publish p496_route null" % where)
        ops = _int_field(record, "ops", where)
        if ops != 2 * expected:
            raise RecordError(
                "%s: ops (%d) != 2 * independently expected free count (%d)"
                % (where, ops, expected)
            )
        return {"scenario": scenario, "arm": arm, "scale": scale}
    if not isinstance(route, dict):
        raise RecordError("%s: sefer must publish a p496_route object" % where)
    if route.get("applicable") is not True:
        raise RecordError("%s: sefer p496_route.applicable must be true" % where)
    counts = {key: _int_field(route, key, where) for key in COUNT_KEYS}
    free_count = counts["free_count"]
    if free_count <= 0:
        raise RecordError("%s: free_count must be > 0" % where)
    if counts["probes"] != free_count:
        raise RecordError("%s: probes != free_count" % where)
    if counts["memo_hits"] + counts["memo_misses"] != free_count:
        raise RecordError("%s: memo_hits + memo_misses != free_count" % where)
    outcome_sum = sum(counts[key] for key in OUTCOME_KEYS)
    if outcome_sum != counts["memo_misses"]:
        raise RecordError(
            "%s: four outcomes (%d) != memo_misses (%d)"
            % (where, outcome_sum, counts["memo_misses"])
        )
    if counts["observer_none"] != 0:
        raise RecordError("%s: observer_none must be 0 for sefer" % where)
    if free_count != expected:
        raise RecordError(
            "%s: free_count (%d) != independently expected free count (%d) "
            "for scenario=%s seed=%d scale=%s"
            % (
                where,
                free_count,
                expected,
                scenario,
                EXPECTED_SEED,
                _fmt_scale(scale),
            )
        )
    if counts["probes"] != expected:
        raise RecordError(
            "%s: probes (%d) != independently expected free count (%d)"
            % (where, counts["probes"], expected)
        )
    ops = _int_field(record, "ops", where)
    if ops != 2 * expected:
        raise RecordError(
            "%s: ops (%d) != 2 * independently expected free count (%d)"
            % (where, ops, expected)
        )
    if (
        scenario == "grow64"
        and counts["memo_misses"] * GROW64_MEMO_MISS_DEN
        > free_count * GROW64_MEMO_MISS_NUM
    ):
        raise RecordError(
            "%s: grow64 memo misses exceed the conservative rarity contrast"
            % where
        )
    return {
        "scenario": scenario,
        "arm": arm,
        "scale": scale,
        **counts,
    }


def load_records(paths):
    records = []
    for path in sorted(paths):
        text = Path(path).read_text(encoding="utf-8")
        try:
            record = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RecordError("%s: invalid JSON: %s" % (path, exc)) from exc
        records.append(validate_record(record, str(path)))
    return records


def records_in_dir(directory):
    return [path for path in Path(directory).glob(RECORD_GLOB)]


def validate_coverage(records, scenarios=None):
    """Fail closed unless the records cover the exact scenario x scale matrix.

    Every ``(scenario, arm, scale)`` must appear exactly once: no missing
    scenario x scale pair, no missing arm, no duplicates, and no scenario
    outside the requested scope. A narrowed ``scenarios`` tuple is used by the
    per-scenario slot job; the default covers the full matrix.
    """
    wanted = tuple(scenarios) if scenarios else EXPECTED_SCENARIOS
    expected_pairs = {
        (scenario, scale) for scenario in wanted for scale in EXPECTED_SCALES
    }
    seen = {}
    for record in records:
        key = (record["scenario"], record["arm"], record["scale"])
        seen[key] = seen.get(key, 0) + 1
    duplicates = sorted(key for key, count in seen.items() if count > 1)
    if duplicates:
        raise RecordError("duplicate P496 records for %r" % (duplicates,))
    observed_pairs = {
        (record["scenario"], record["scale"]) for record in records
    }
    missing = sorted(expected_pairs - observed_pairs)
    if missing:
        raise RecordError("missing scenario x scale records: %r" % (missing,))
    unexpected = sorted(pair for pair in observed_pairs if pair[0] not in wanted)
    if unexpected:
        raise RecordError("unexpected scenario x scale records: %r" % (unexpected,))
    for scenario, scale in sorted(expected_pairs):
        for arm in EXPECTED_ARMS:
            if (scenario, arm, scale) not in seen:
                raise RecordError(
                    "missing record for scenario=%s scale=%s arm=%s"
                    % (scenario, scale, arm)
                )


def _fmt_scale(scale):
    return "%g" % scale


def render_table(rows):
    header = (
        "| Scenario | Scale | Arm | free_count | memo_hits | memo_misses | "
        "own_only (count/free; count/misses) | bank_only (count/free; count/misses) | "
        "both (count/free; count/misses) | neither (count/free; count/misses) |\n"
        "|---|---:|---:|---:|---:|---:|---|---|---|---|\n"
    )
    if not rows:
        return header + (
            "| _no P496 records_ | — | — | — | — | — | — | — | — | — |\n"
        )
    body = []
    for row in rows:
        fmt = dict(row)
        fmt["scale"] = _fmt_scale(row["scale"])
        for key in OUTCOME_KEYS:
            fmt[key] = "%d (%d/%d; %d/%d)" % (
                row[key], row[key], row["free_count"],
                row[key], row["memo_misses"]
            )
        body.append(
            "| {scenario} | {scale} | {arm} | {free_count} | {memo_hits} | "
            "{memo_misses} | {own_only} | {bank_only} | {both} | {neither} |\n".format(
                **fmt
            )
        )
    return header + "".join(body)


def splice_block(report_text, block):
    start = report_text.find(BEGIN)
    end = report_text.find(END)
    if start < 0 or end < 0 or end < start:
        raise RecordError("report is missing the P496 generated-block markers")
    return report_text[: start + len(BEGIN)] + "\n" + block + report_text[end:]


def write_report(report_path, rows):
    report = Path(report_path)
    text = report.read_text(encoding="utf-8")
    report.write_text(splice_block(text, render_table(rows)), encoding="utf-8")


def check_report(report_path, rows):
    report = Path(report_path)
    text = report.read_text(encoding="utf-8")
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise RecordError("report must contain exactly one P496 generated-block marker pair")
    start = text.find(BEGIN)
    end = text.find(END)
    if start < 0 or end < 0 or end < start:
        raise RecordError("report is missing the P496 generated-block markers")
    expected = splice_block(text, render_table(rows))
    if text != expected:
        raise RecordError("report generated block does not match reducer output")


def reduce_cmd(args):
    paths = list(args.records or [])
    if args.records_dir:
        paths.extend(records_in_dir(args.records_dir))
    records = load_records(paths)
    validate_coverage(records, args.scenario)
    rows = [record for record in records if record["arm"] == "sefer"]
    if args.check_report:
        if not args.report:
            raise RecordError("--check-report requires --report")
        check_report(args.report, rows)
        sys.stdout.write("P496 report generated block OK\n")
    elif args.report:
        write_report(args.report, rows)
    else:
        sys.stdout.write(render_table(rows))
    return 0


SELFTEST_SEED = EXPECTED_SEED


def _safe_expected(scenario, seed, scale):
    """Fixture count for valid inputs; 1000 only for records meant to fail
    validation before the independent-count check (invalid scale/seed)."""
    if (
        scenario in EXPECTED_SCENARIOS
        and scale in EXPECTED_SCALES
        and not isinstance(scale, bool)
        and not isinstance(seed, bool)
        and isinstance(seed, int)
        and 0 <= seed <= U64_MAX
    ):
        return expected_free_count(scenario, seed, scale)
    return 1000


def _selftest_record(scenario="grow64", arm="sefer", scale=1.0, **overrides):
    seed = overrides.pop("seed", SELFTEST_SEED)
    ops = overrides.pop("ops", None)
    marker = overrides.pop("p496_diagnostic_only", True)
    expected = _safe_expected(scenario, seed, scale)
    if ops is None:
        ops = 2 * expected
    route = {
        "applicable": True,
        "free_count": expected,
        "probes": expected,
        "memo_hits": expected - 1,
        "memo_misses": 1,
        "own_only": 1,
        "bank_only": 0,
        "both": 0,
        "neither": 0,
        "observer_none": 0,
    }
    route.update(overrides)
    return {
        "scenario": scenario,
        "arm": arm,
        "scale": scale,
        "seed": seed,
        "ops": ops,
        "p496_route": route,
        "p496_diagnostic_only": marker,
    }


def _na_record(scenario="grow64", arm="mi", scale=1.0, **overrides):
    seed = overrides.pop("seed", SELFTEST_SEED)
    ops = overrides.pop("ops", None)
    marker = overrides.pop("p496_diagnostic_only", True)
    if ops is None:
        ops = 2 * _safe_expected(scenario, seed, scale)
    record = {
        "scenario": scenario,
        "arm": arm,
        "scale": scale,
        "seed": seed,
        "ops": ops,
        "p496_route": None,
        "p496_diagnostic_only": marker,
    }
    record.update(overrides)
    return record


def _full_set(scenarios=EXPECTED_SCENARIOS):
    records = []
    for scenario in scenarios:
        for scale in EXPECTED_SCALES:
            for arm in EXPECTED_ARMS:
                if arm == "sefer":
                    records.append(_selftest_record(scenario, arm, scale=scale))
                else:
                    records.append(_na_record(scenario, arm, scale=scale))
    return records


def _expect_error(record, label):
    try:
        validate_record(record, label)
    except RecordError:
        return
    raise AssertionError("selftest: %s was unexpectedly accepted" % label)


def _expect_coverage_error(records, label, scenarios=None):
    try:
        validate_coverage(records, scenarios)
    except RecordError:
        return
    raise AssertionError("selftest: %s was unexpectedly accepted" % label)


def selftest_cmd(args):
    del args
    cases = 0

    def ok(record, label):
        nonlocal cases
        validate_record(record, label)
        cases += 1

    # Positive controls: both scales validate and are canonicalised, and the
    # fixture window equals the independent grow64 / growmix expected count.
    grow64_scale1 = expected_free_count("grow64", SELFTEST_SEED, 1.0)
    grow64_scale0125 = expected_free_count("grow64", SELFTEST_SEED, 0.125)
    growmix_scale1 = expected_free_count("growmix", SELFTEST_SEED, 1.0)
    assert grow64_scale1 == int((GIB * 1.0) / 64)
    assert grow64_scale0125 == int((GIB * 0.125) / 64)
    assert growmix_scale1 > 0
    row = validate_record(_selftest_record(), "grow64 sefer scale 1")
    assert row["memo_misses"] == 1 and row["scale"] == 1.0
    assert row["free_count"] == grow64_scale1 == row["probes"]
    cases += 1
    ok(_selftest_record("growmix", scale=0.125), "growmix sefer scale 0.125")
    ok(_selftest_record("growmix", scale=1.0), "growmix sefer scale 1")
    rows = [
        validate_record(_na_record("grow64", "mi", 1.0), "mi"),
        validate_record(_na_record("growmix", "sys", 0.125), "sys"),
    ]
    assert all(item["scale"] in EXPECTED_SCALES for item in rows)
    cases += 2

    # Coverage positive controls: full matrix, and each narrowed scenario.
    validate_coverage(_full_set())
    validate_coverage(_full_set(("grow64",)), ["grow64"])
    validate_coverage(_full_set(("growmix",)), ["growmix"])
    cases += 3

    # Oracle negative controls.
    _expect_error(_selftest_record(probes=grow64_scale1 - 1),
                  "probes != free_count")
    _expect_error(_selftest_record(memo_hits=grow64_scale1 - 1,
                                   memo_misses=2, own_only=2), "memo sum")
    _expect_error(_selftest_record(neither=2), "outcome sum")
    _expect_error(_selftest_record(observer_none=1), "observer none")
    _expect_error(_selftest_record(ops=0, free_count=0, probes=0, memo_hits=0,
                                   memo_misses=0, own_only=0, bank_only=0,
                                   both=0, neither=0), "zero window")
    cases += 5

    # Contrast negative control: at the grow64 bound passes, above the bound
    # fails for grow64; the same above-bound ratio is fine for growmix.
    ok(_selftest_record(memo_hits=grow64_scale1 - 1, memo_misses=1,
                        own_only=1, bank_only=0, both=0, neither=0),
       "grow64 at bound")
    grow64_above = grow64_scale1 // GROW64_MEMO_MISS_DEN + 1
    assert grow64_above * GROW64_MEMO_MISS_DEN > grow64_scale1
    _expect_error(_selftest_record(
        memo_hits=grow64_scale1 - grow64_above, memo_misses=grow64_above,
        own_only=grow64_above, bank_only=0, both=0, neither=0),
        "grow64 above bound")
    growmix_above = growmix_scale1 // GROW64_MEMO_MISS_DEN + 1
    assert growmix_above * GROW64_MEMO_MISS_DEN > growmix_scale1
    ok(_selftest_record(
        "growmix", memo_hits=growmix_scale1 - growmix_above,
        memo_misses=growmix_above, own_only=growmix_above,
        bank_only=0, both=0, neither=0), "growmix above bound")
    cases += 3

    # N/A negative controls: mi/sys object is rejected; sefer null is rejected;
    # an absent p496_route key fails closed on EITHER sefer or mi/sys (mi/sys
    # must publish an explicit JSON null, not merely omit the key).
    _expect_error(_selftest_record(arm="mi"), "mi object")
    _expect_error(_selftest_record(arm="sys"), "sys object")
    sefer_null = _selftest_record()
    sefer_null["p496_route"] = None
    _expect_error(sefer_null, "sefer null")
    _expect_error(_selftest_record(scenario="regrow"), "untargeted scenario")
    mi_missing = _na_record("grow64", "mi", 1.0)
    mi_missing.pop("p496_route")
    _expect_error(mi_missing, "mi missing p496_route key")
    sys_missing = _na_record("grow64", "sys", 1.0)
    sys_missing.pop("p496_route")
    _expect_error(sys_missing, "sys missing p496_route key")
    sefer_missing = _selftest_record()
    sefer_missing.pop("p496_route")
    _expect_error(sefer_missing, "sefer missing p496_route key")
    cases += 7

    # Root diagnostic-marker controls: the marker is mandatory on EVERY arm
    # (sefer/mi/sys) and must be exactly boolean true; absent, false, the
    # integer 1, the string "true" and null all fail closed.
    for arm in EXPECTED_ARMS:
        marker_missing = (
            _selftest_record() if arm == "sefer" else _na_record("grow64", arm, 1.0)
        )
        marker_missing.pop("p496_diagnostic_only")
        _expect_error(marker_missing, "%s missing p496_diagnostic_only" % arm)
    cases += 3
    _expect_error(_selftest_record(p496_diagnostic_only=False), "marker false")
    _expect_error(_selftest_record(p496_diagnostic_only=1), "marker integer 1")
    _expect_error(_selftest_record(p496_diagnostic_only="true"), "marker string")
    _expect_error(_selftest_record(p496_diagnostic_only=None), "marker null")
    _expect_error(_na_record(p496_diagnostic_only=False), "mi marker false")
    _expect_error(_na_record("grow64", "sys", 1.0, p496_diagnostic_only=1),
                  "sys marker integer 1")
    cases += 6

    # Scale negative controls: an unsupported scale, a missing scale, a
    # boolean/non-finite/string scale, and an N/A arm with a bad scale all fail.
    _expect_error(_selftest_record(scale=0.5), "unsupported scale")
    _expect_error(_selftest_record(scale=2.0), "out-of-matrix scale")
    missing_scale = _selftest_record()
    missing_scale.pop("scale")
    _expect_error(missing_scale, "missing scale")
    _expect_error(_na_record(scale=0.5), "mi unsupported scale")
    _expect_error(_selftest_record(scale=True), "boolean scale")
    _expect_error(_selftest_record(scale="1.0"), "string scale")
    _expect_error(_selftest_record(scale=float("nan")), "non-finite scale")
    cases += 7

    # Seed negative controls: the u64 seed is mandatory, cannot be a boolean,
    # cannot be negative/out of u64 range, and numeric conversion is strict
    # (floats and strings fail closed rather than being coerced).
    missing_seed = _selftest_record()
    missing_seed.pop("seed")
    _expect_error(missing_seed, "missing seed")
    _expect_error(_selftest_record(seed=True), "boolean seed")
    _expect_error(_selftest_record(seed=-1), "negative seed")
    _expect_error(_selftest_record(seed=1 << 64), "seed above u64")
    _expect_error(_selftest_record(seed=1001.0), "non-integer seed")
    _expect_error(_selftest_record(seed="1001"), "string seed")
    na_missing_seed = _na_record()
    na_missing_seed.pop("seed")
    _expect_error(na_missing_seed, "mi missing seed")
    cases += 7

    # Counterfactual / wrong-seed controls. Pre-fix, validate_record computed
    # expected_free_count(scenario, record.seed, scale): a fully coherent record
    # with seed 999 for growmix (free_count = probes = 1459978, ops = 2919956,
    # all oracle identities satisfied for that seed) was accepted even though
    # the slot pre-registers seed 1001 (growmix count 1459665 at scale 1). The
    # fixed reducer pins the independent oracle to EXPECTED_SEED and rejects a
    # wrong seed even when every count and ops is internally coherent for it.
    wrong_seed = 999
    wrong_growmix_expected = expected_free_count("growmix", wrong_seed, 1.0)
    assert wrong_seed != EXPECTED_SEED
    assert wrong_growmix_expected != growmix_scale1
    wrong_growmix = _selftest_record("growmix", seed=wrong_seed, scale=1.0)
    assert wrong_growmix["ops"] == 2 * wrong_growmix_expected
    assert wrong_growmix["p496_route"]["free_count"] == wrong_growmix_expected
    assert wrong_growmix["p496_route"]["probes"] == wrong_growmix_expected
    _expect_error(wrong_growmix,
                  "growmix wrong seed with internally coherent counts")
    wrong_grow64 = _selftest_record("grow64", seed=wrong_seed, scale=1.0)
    assert wrong_grow64["ops"] == 2 * grow64_scale1
    _expect_error(wrong_grow64,
                  "grow64 wrong seed with slot-consistent counts")
    wrong_na = _na_record("growmix", "mi", seed=wrong_seed, scale=1.0)
    assert wrong_na["ops"] == 2 * wrong_growmix_expected
    _expect_error(wrong_na,
                  "mi wrong seed with internally coherent ops")
    cases += 3

    # Root ops must equal 2 * independently expected free count (N alloc + N
    # free), for sefer and for the N/A arms; a missing ops fails closed too.
    _expect_error(_selftest_record(ops=2 * grow64_scale1 - 1),
                  "sefer ops mismatch")
    missing_ops = _selftest_record()
    missing_ops.pop("ops")
    _expect_error(missing_ops, "sefer missing ops")
    _expect_error(_na_record(ops=2 * grow64_scale1 + 1),
                  "mi ops mismatch")
    cases += 3

    # Independent-window negative control: internally consistent Sefer counts
    # (probes == free_count, memo_hits + memo_misses == free_count, four
    # outcomes sum to memo_misses, observer_none == 0, grow64 contrast passes,
    # root ops == 2 * shortened count) but the shortened window disagrees with
    # the independent seed/scale expected free count.
    grow64_short = grow64_scale1 // 2
    short_grow64 = _selftest_record(
        ops=2 * grow64_short,
        free_count=grow64_short,
        probes=grow64_short,
        memo_hits=grow64_short - 1,
        memo_misses=1,
        own_only=1,
        bank_only=0,
        both=0,
        neither=0,
    )
    _expect_error(short_grow64, "grow64 internally consistent shortened window")
    growmix_short = growmix_scale1 // 2
    short_growmix = _selftest_record(
        "growmix",
        ops=2 * growmix_short,
        free_count=growmix_short,
        probes=growmix_short,
        memo_hits=growmix_short - 1,
        memo_misses=1,
        own_only=1,
        bank_only=0,
        both=0,
        neither=0,
    )
    _expect_error(short_growmix,
                  "growmix internally consistent shortened window")
    cases += 2

    # Coverage negative controls: a missing scale, a duplicate record, a
    # missing arm, and a scenario outside the narrowed scope are all rejected.
    _expect_coverage_error(
        [r for r in _full_set()
         if not (r["scenario"] == "growmix" and r["scale"] == 0.125)],
        "missing one scale",
    )
    _expect_coverage_error(
        _full_set() + [_selftest_record("grow64", "sefer", scale=1.0)],
        "duplicate record",
    )
    _expect_coverage_error(
        [r for r in _full_set()
         if not (r["scenario"] == "grow64" and r["scale"] == 0.125
                 and r["arm"] == "sys")],
        "missing arm",
    )
    _expect_coverage_error(
        _full_set(), "unexpected scenario under narrow scope", ["grow64"]
    )
    _expect_coverage_error(
        [r for r in _full_set() if r["scale"] == 1.0],
        "only scale 1 present",
    )
    cases += 5

    # Table generation: Scale column plus the four outcome columns; the empty
    # set is explicit and the 0.125 scale renders correctly.
    table = render_table([row])
    assert "| Scale |" in table
    for key in OUTCOME_KEYS:
        assert key in table
    assert "| 1 |" in table
    scaled = validate_record(_selftest_record(scale=0.125), "grow64 0.125")
    assert "| 0.125 |" in render_table([scaled])
    assert "1 (1/%d; 1/1)" % row["free_count"] in table
    assert "0 (0/%d; 0/1)" % row["free_count"] in table
    zero_miss = dict(row)
    zero_miss.update(memo_misses=0, memo_hits=row["free_count"],
                     own_only=0, bank_only=0, both=0, neither=0)
    zero_table = render_table([zero_miss])
    assert "0/0" in zero_table
    assert "no P496 records" in render_table([])
    cases += 3

    # Generated-block splice is idempotent (no duplicate blocks).
    doc = "# report\n" + BEGIN + "\nold\n" + END + "\n"
    spliced = splice_block(doc, table)
    assert spliced.count(BEGIN) == 1 and spliced.count(END) == 1
    assert splice_block(spliced, table) == spliced
    cwd_report = Path.cwd() / "p496-selftest-report.md"
    cwd_report_existed = cwd_report.exists()
    cwd_report_bytes = cwd_report.read_bytes() if cwd_report_existed else None
    with tempfile.TemporaryDirectory() as temp_dir:
        check_doc = Path(temp_dir) / "p496-selftest-report.md"
        check_doc.write_text(spliced, encoding="utf-8")
        check_report(check_doc, [row])
        check_doc.write_text(spliced.replace(table, table.replace("1 (1/", "2 (2/", 1)), encoding="utf-8")
        try:
            check_report(check_doc, [row])
        except RecordError:
            pass
        else:
            raise AssertionError("selftest: --check-report accepted altered block")
        check_doc.write_text(spliced + BEGIN + "\nold\n" + END + "\n", encoding="utf-8")
        try:
            check_report(check_doc, [row])
        except RecordError:
            pass
        else:
            raise AssertionError("selftest: --check-report accepted duplicate markers")
    if cwd_report_existed:
        assert cwd_report.exists() and cwd_report.read_bytes() == cwd_report_bytes, \
            "selftest modified the pre-existing cwd report"
    else:
        assert not cwd_report.exists(), "selftest created a report in cwd"
    cases += 2

    print("p496_slot_tools selftest OK (%d cases)" % cases)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true",
                        help="run synthetic positive/negative controls")
    sub = parser.add_subparsers(dest="command")
    reduce_parser = sub.add_parser("reduce", help="validate raw records and render the table")
    reduce_parser.add_argument("--records", nargs="*", default=[])
    reduce_parser.add_argument("--records-dir")
    reduce_parser.add_argument("--report")
    reduce_parser.add_argument("--check-report", action="store_true",
                               help="check the generated block without writing")
    reduce_parser.add_argument(
        "--scenario",
        action="append",
        choices=list(EXPECTED_SCENARIOS),
        help="narrow the required scenario x scale matrix to one scenario "
        "(repeatable); default requires the full two-scenario matrix",
    )
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest_cmd(args)
    if args.command == "reduce":
        return reduce_cmd(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RecordError as exc:
        sys.stderr.write("p496_slot_tools: %s\n" % exc)
        sys.exit(1)
