#!/usr/bin/env python3
"""P320 profiling-slot CI-only driver: one child process per judge run of
examples/g1_wild_judge (`g1_wild_judge <scenario> <arm> <seed> <scale>`),
ONE release binary per campaign (single sha256).

Cargo-free, git-free, dependency-free: the driver only posix_spawn/wait4s
the already-built judge binary and appends strict JSONL records to `--out`,
flushed line by line so FILE ORDER IS THE ACTUAL LAUNCH ORDER. The workflow
gzip-compresses the raw output and writes the `machine.txt` identity file
next to it (consumed by p320_reducer.py; the driver cannot produce HEAD /
rustc / binary-sha lines of the SECOND build without invoking git/cargo,
which it must not). The driver takes an ABSOLUTE --bin path but records
only the BASENAME in each record (`bin`), so the raw file is host-path-free;
the full binary identity is `bin_sha256` + machine.txt.

TWO invocation modes, run by the workflow as two separate campaigns:

* TIMED (default, `--out raw.jsonl`): the judge runs bare (no profiler).
  These ns_per_op values are the clean, unprofiled campaign times.
* PROFILED (`--perf <perf> --profile-dir DIR --out profile.jsonl`): EVERY
  one of the same launches is wrapped as
      perf record -F 1999 -e cpu-clock --call-graph fp -o <data> -- <judge> ...
  so each of the 16 per-(arm, scenario) launches writes its own
  `<scenario>-<arm>.<rep>.perf.data` under --profile-dir. Records carry
  `"profiled": true`, the perf argv (`perf_argv`) and the per-run
  `perf_data` path basename; their ns_per_op values are measured UNDER
  cpu-clock sampling (profiling overhead) and are NEVER comparable to the
  timed campaign — the reducer reports them separately and labels them as
  profiled. Both modes keep the same judge stdout contract, hashes, pair
  checksums and the same per-cell balanced position schedule below.

* PREFLIGHT PROBE (`--probe --bin ABS --scenario grow64 --arm sefer
  --scale 0.25`): spawns EXACTLY ONE real judge process (no perf, no
  campaign), captures its stdout, builds the ONE shared record via
  `build_record` and validates it with the SAME `validate_record` the
  campaign launches use. This proves, before the long timed/profiled
  loops, that (a) the judge binary runs and emits the actual stdout JSON
  contract, and (b) the campaign's record construction and validation
  semantics are the ones the reducer enforces. The probe never writes a
  campaign file and never builds anything.

Schedule (default): REPS=16 repetitions x 6 scenarios x 2 arms = 192
records per campaign. Scenarios, manifest order: grow64, growmix, regrow,
wild, phase and the control grow1k; per repetition the scenario list is
ROTATED by the rep index ((rep-1) % 6) for warm-up balance only — the arm
order is NOT tied to the scenario visit index. Instead the two arms run as
ONE PAIR per scenario whose order ALTERNATES BY REP PARITY INSIDE EACH
SCENARIO CELL: odd reps launch (sefer, mi), even reps launch (mi, sefer)
for EVERY scenario independently. Across the 16 reps each scenario cell
therefore runs each arm EXACTLY 8 times at position 0 and EXACTLY 8 times
at position 1 (8 pairs, ABBA/BAAB blocks formed within the cell by rep
parity). `pos` is 0|1 inside the pair; `pair` echoes AB|BA; `order` echoes
the rotated scenario list. The reducer validates per cell: exactly 16
records, 8 per arm at each position (an imbalance is a hard rejection).

Judge stdout contract (exactly one `{`-line; mirrors the emit in
examples/g1_wild_judge/enabled.rs lines 814-836/980 — the ACTUAL shape,
NOT a closed nine-key schema): MANDATORY base keys
  {scenario, arm, seed, scale, ops, ns_per_op, peak_rss, end_rss, checksum}
with the production build's UNCONDITIONAL extras pool_req, pool_res,
thp_req, thp_res, thp_hinted, thp_req_applies, anon_huge_peak, anon_huge_end,
user_ms, kernel_ms, faults — plus any cfg-gated extras (p222_*, lane_second_chance,
tier1_*, wall_ns, prof, seg metrics, …) that the build emits. Validation
enforces the mandatory subset with types (seed/scale echo, finite positive
ns_per_op, non-negative integers for the integer keys) and PRESERVES the
complete JSON object verbatim in the record's `data` field; extra keys are
allowed and are never stripped (the `stdout` byte-equality check keeps the
full literal). `seed` and `scale` must echo the launch arguments.

The ONE record-construction function `build_record` and the ONE validator
`validate_record` (including `validate_perf_argv` and `validate_judge_data`
below) are shared: `run()` uses them for real launches, the `--probe`
preflight uses them, and p320_reducer.py imports them for its --selftest
fixtures, so selftest records and real records CANNOT diverge.

usage:
  p320_driver.py --bin <g1_wild_judge> --out raw.jsonl [--reps 16]
  p320_driver.py --bin <g1_wild_judge> --out profile.jsonl \
      --perf <perf> --profile-dir DIR [--reps 16]
  p320_driver.py --probe --bin <g1_wild_judge> --scenario grow64 \
      --arm sefer --scale 0.25
  p320_driver.py --selftest      # no-launch schedule/validator self-test
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile

FAMILY = "p320"
SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase", "grow1k")
CONTROL = "grow1k"          # descriptive control scenario, no special casing
ARMS = ("sefer", "mi")
SEED = 1
SCALE = 1.0
REPS = 16
PERF_FREQ = "1999"          # cpu-clock sampling frequency for the profiled pass
                            # (owner-requested range 997-1999 Hz; 1999 Hz is the top)
# MANDATORY judge JSON base keys (enabled.rs lines 814-836/980 emit these
# PLUS unconditional extras pool_req/pool_res/thp_req/thp_res/thp_hinted/
# thp_req_applies/anon_huge_peak/anon_huge_end/user_ms/kernel_ms/faults and cfg-gated
# extras; extras are ALLOWED and preserved, never stripped).
JUDGE_BASE_KEYS = ("scenario", "arm", "seed", "scale", "ops", "ns_per_op",
                   "peak_rss", "end_rss", "checksum")
JUDGE_INT_KEYS = ("ops", "peak_rss", "end_rss", "checksum")
# KNOWN unconditional extras emitted by enabled.rs lines 814-836/980: their
# types are validated WHEN PRESENT (integer counters vs numeric ms values),
# but they are NOT mandatory and UNKNOWN future extras are never constrained.
# thp_req/thp_res are NOT in the generic list: they carry the special
# cross-field THP rule below (see _validate_thp_fields).
JUDGE_EXTRA_INT_KEYS = ("pool_req", "pool_res", "thp_hinted",
                        "anon_huge_peak", "anon_huge_end", "faults")
JUDGE_EXTRA_NUM_KEYS = ("user_ms", "kernel_ms")
# Appended unconditional THP flag (enabled.rs line 698): validated STRICTLY
# as a bool when present, with the cross-field rule in _validate_thp_fields.
JUDGE_EXTRA_BOOL_KEYS = ("thp_req_applies",)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scenario_order(rep):
    """Manifest order rotated by the rep index: rep 1 starts at scenario 0.
    Warm-up balance ONLY — the arm order never depends on this rotation."""
    k = (rep - 1) % len(SCENARIOS)
    return SCENARIOS[k:] + SCENARIOS[:k]


def pair_order(scenario, rep):
    """Balanced arm order INSIDE every scenario cell, by rep parity and
    independently of the 6-way scenario rotation: odd reps (sefer, mi),
    even reps (mi, sefer) for EVERY scenario. Across REPS=16 each arm is
    at position 0 exactly 8 times and at position 1 exactly 8 times per
    cell."""
    return ("sefer", "mi") if rep % 2 == 1 else ("mi", "sefer")


def scale_token(scale):
    """The judge launch token for a scale value: integral scales print as
    integers (`1`), fractional ones as their literal (`0.25`)."""
    return str(int(scale)) if float(scale) == int(scale) else str(scale)


def perf_data_name(scenario, arm, rep):
    """One distinct perf.data file per profiled launch."""
    return f"{scenario}-{arm}.{rep}.perf.data"


def _num_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and v != float("inf"))


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _validate_thp_fields(data, where):
    """Special cross-field rule for the THP judge fields (NOT the generic
    extra typing). P320 arms are ONLY `sefer` and `mi` (ARMS — never
    `sefer_pool`), and the source (enabled.rs lines 673-698) sets
    thp_req_applies = matches!(arm, Arm::SeferPool), so on every P320
    record the flag, when present, is FALSE and thp_req/thp_res are JSON
    null:

    * thp_req_applies PRESENT (membership, never `.get`): must be a STRICT
      bool — an explicit JSON null is rejected here, NOT silently treated
      as a legacy/absent flag. True is invalid for P320 arms (the source
      usage knows no pool arm). False requires BOTH thp_req and thp_res
      keys to be PRESENT and exactly None (JSON null; missing keys or any
      other value are rejected).
    * thp_req_applies ABSENT (HISTORICAL legacy records): numeric
      thp_req/thp_res (sometimes 0 in fixtures) remain accepted, but they
      are NOT interpreted as a threshold application — this validator only
      type-checks them. Legacy req/res null is rejected (only the flag
      distinguishes the new false/null shape).
    * thp_hinted must always be a non-negative integer when present.

    Unknown extras stay unconstrained; the complete JSON object is
    preserved by the caller either way."""
    if "thp_hinted" in data and not _nonneg_int(data["thp_hinted"]):
        raise SystemExit(f"{where}: thp_hinted must be a non-negative "
                         f"integer when present, got {data['thp_hinted']!r}")
    # Membership test, not `.get`: an explicit JSON null must be rejected
    # as a bad flag, not conflated with the flag-absent legacy shape.
    if "thp_req_applies" in data:
        applies = data["thp_req_applies"]
        if not isinstance(applies, bool):
            raise SystemExit(f"{where}: thp_req_applies must be a strict "
                             f"bool when present (JSON null is rejected, "
                             f"not treated as absent), got {applies!r}")
        if applies:
            raise SystemExit(f"{where}: thp_req_applies must be false for "
                             f"P320 arms {ARMS} (no pool arm exists in this "
                             f"source usage), got true")
        for k in ("thp_req", "thp_res"):
            if k not in data:
                raise SystemExit(f"{where}: thp_req_applies false requires "
                                 f"{k} to be PRESENT and JSON null, got "
                                 f"missing key")
            if data[k] is not None:
                raise SystemExit(f"{where}: thp_req_applies false requires "
                                 f"{k} to be exactly None (JSON null), got "
                                 f"{data[k]!r}")
    else:
        # Legacy records: flag absent, numeric counters (never read as a
        # threshold application here — pure type check).
        for k in ("thp_req", "thp_res"):
            if k in data and not _nonneg_int(data[k]):
                raise SystemExit(f"{where}: legacy {k} must be a "
                                 f"non-negative integer when present (flag "
                                 f"absent), got {data[k]!r}")


def build_record(bin_base, bin_sha, scenario, arm, rep, pos, order, argv,
                 exit_code, rusage, stdout, data, profiled=False,
                 perf_data=None, perf_argv=None, scale=SCALE):
    """The ONE record constructor (shared with p320_reducer.py --selftest
    and the --probe preflight).

    `bin_base` is the BASENAME of the judge binary; `bin_sha` its sha256.
    `argv` is the JUDGE argv (never the perf wrapper). For profiled runs
    `perf_argv` is the executed perf argv and `perf_data` the basename of
    this launch's own perf.data file. `data` is the parsed judge JSON line
    (kept nested, COMPLETE with every extra key, so the reducer can
    re-verify byte equality against `stdout`)."""
    return {
        "family": FAMILY,
        "scenario": scenario,
        "arm": arm,
        "rep": rep,
        "pos": pos,
        "pair": "AB" if rep % 2 == 1 else "BA",   # cell-local ABBA/BAAB parity
        "order": ",".join(order),
        "profiled": profiled,
        "perf_data": perf_data,
        "bin": bin_base,
        "bin_sha256": bin_sha,
        "argv": argv,
        "perf_argv": perf_argv,
        "seed": SEED,
        "scale": scale,
        "exit": exit_code,
        "rusage": {
            "utime_s": rusage.ru_utime,
            "stime_s": rusage.ru_stime,
            "minflt": rusage.ru_minflt,
            "majflt": rusage.ru_majflt,
            "maxrss_kb": rusage.ru_maxrss,
        },
        "stdout": stdout,
        "data": data,
    }


def validate_perf_argv(pa, judge_argv, rec, where):
    """Shared perf_argv validation (owned here, called by validate_record
    and mirrored by p320_reducer.py): the argv token immediately after the
    `--` separator must be the ABSOLUTE judge binary path whose BASENAME
    matches the record's `bin`, and the remaining suffix must be EXACTLY
    `<scenario> <arm> <seed> <scale>`."""
    if not pa or os.path.basename(pa[0]) != "perf" or len(pa) < 2 \
            or pa[1] != "record" or "--" not in pa:
        raise SystemExit(f"{where}: perf_argv must be a "
                         f"`perf record ... -- <judge ...>` argv")
    tail = pa[pa.index("--") + 1:]
    if not tail:
        raise SystemExit(f"{where}: perf_argv has no judge after `--`")
    if not os.path.isabs(tail[0]):
        raise SystemExit(f"{where}: perf_argv judge path {tail[0]!r} must be "
                         f"ABSOLUTE")
    if os.path.basename(tail[0]) != rec["bin"]:
        raise SystemExit(f"{where}: perf_argv judge basename "
                         f"{os.path.basename(tail[0])!r} != record bin "
                         f"{rec['bin']!r}")
    want = [rec["scenario"], rec["arm"], str(rec["seed"]),
            scale_token(rec["scale"])]
    if tail[1:] != want:
        raise SystemExit(f"{where}: perf_argv judge suffix {tail[1:]!r} must "
                         f"be exactly {want!r}")
    if "-e" not in pa or "cpu-clock" not in pa:
        raise SystemExit(f"{where}: perf_argv must record -e cpu-clock")
    if "-F" not in pa or pa[pa.index("-F") + 1] != PERF_FREQ:
        raise SystemExit(f"{where}: perf_argv must request -F "
                         f"{PERF_FREQ} (the profiled sampling frequency)")


def validate_judge_data(data, rec, where):
    """Shared judge JSON validation (owned here, mirrored by
    p320_reducer.py): the MANDATORY base key subset with types; extras are
    allowed and the complete object is preserved by the caller."""
    if not isinstance(data, dict) \
            or not set(JUDGE_BASE_KEYS) <= set(data):
        missing = sorted(set(JUDGE_BASE_KEYS) - set(data)) \
            if isinstance(data, dict) else None
        raise SystemExit(f"{where}: judge JSON must contain the mandatory "
                         f"base keys {JUDGE_BASE_KEYS} (extras allowed); "
                         f"missing {missing}, got "
                         f"{sorted(data) if isinstance(data, dict) else data!r}")
    if data["scenario"] != rec["scenario"] or data["arm"] != rec["arm"]:
        raise SystemExit(f"{where}: scenario/arm echo mismatch: "
                         f"{data['scenario']!r}/{data['arm']!r} vs "
                         f"{rec['scenario']!r}/{rec['arm']!r}")
    if data["seed"] != rec["seed"]:
        raise SystemExit(f"{where}: seed echo {data['seed']!r} != "
                         f"{rec['seed']!r}")
    if data["scale"] != rec["scale"]:
        raise SystemExit(f"{where}: scale echo {data['scale']!r} != "
                         f"{rec['scale']!r}")
    if not _num_pos(data["ns_per_op"]):
        raise SystemExit(f"{where}: ns_per_op must be finite and positive, "
                         f"got {data['ns_per_op']!r}")
    for k in JUDGE_INT_KEYS:
        if not _nonneg_int(data[k]):
            raise SystemExit(f"{where}: {k} must be a non-negative integer, "
                             f"got {data[k]!r}")
    # Known extras are type-checked only when present; unknown extras are
    # allowed and never constrained (future-proof). thp_req_applies is a
    # known OPTIONAL key validated as a strict bool when present.
    for k in JUDGE_EXTRA_BOOL_KEYS:
        if k in data and not isinstance(data[k], bool):
            raise SystemExit(f"{where}: extra {k} must be a strict bool "
                             f"when present, got {data[k]!r}")
    for k in JUDGE_EXTRA_INT_KEYS:
        if k in data and not _nonneg_int(data[k]):
            raise SystemExit(f"{where}: extra {k} must be a non-negative "
                             f"integer when present, got {data[k]!r}")
    for k in JUDGE_EXTRA_NUM_KEYS:
        if k in data and not _num_pos(data[k]):
            raise SystemExit(f"{where}: extra {k} must be finite and "
                             f"positive when present, got {data[k]!r}")
    # Special cross-field THP rule (thp_req/thp_res/thp_req_applies),
    # mirror-checked by p320_reducer.py's child record path.
    _validate_thp_fields(data, where)


def launch(judge_argv, executed_argv, perf_data, bin_base, bin_sha, scenario,
           arm, rep, pos, order, profiled, scale=SCALE):
    """posix_spawn + wait4 one child; `executed_argv` is what runs (the
    perf wrapper in profiled mode, judge_argv[0] == executed_argv[0] in
    timed mode); the judge's stdout comes back through it unchanged."""
    fd_out, p_out = tempfile.mkstemp(prefix="p320_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p320_err_")
    try:
        pid = os.posix_spawn(
            executed_argv[0], executed_argv, os.environ.copy(),
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
            ],
        )
        _, status, ru = os.wait4(pid, 0)
        exit_code = os.waitstatus_to_exitcode(status)
        with os.fdopen(fd_out, "r", encoding="utf8", errors="replace") as f:
            out_text = f.read()
        with os.fdopen(fd_err, "r", encoding="utf8", errors="replace") as f:
            err_text = f.read()
    finally:
        for p in (p_out, p_err):
            try:
                os.unlink(p)
            except OSError:
                pass
    data = parse_stdout(out_text, f"{scenario}/{arm} rep {rep} pos {pos}")
    rec = build_record(bin_base, bin_sha, scenario, arm, rep, pos, order,
                       judge_argv, exit_code, ru, out_text, data,
                       profiled=profiled, perf_data=perf_data,
                       perf_argv=executed_argv if profiled else None,
                       scale=scale)
    validate_record(rec, judge_argv,
                    f"{FAMILY}{'-profiled' if profiled else ''} "
                    f"{scenario}/{arm} rep {rep} pos {pos}")
    if exit_code != 0:
        rec["stderr"] = err_text[-4000:]
    return rec


def probe(bin_path, scenario, arm, scale):
    """The preflight probe: spawn EXACTLY ONE real judge (no perf, no
    campaign), capture stdout, build the ONE shared record and validate it
    with the SAME validate_record the campaign uses. Prints the parsed
    mandatory fields (extras preserved in the record, never stripped)."""
    bin_abs = os.path.abspath(bin_path)
    bin_base = os.path.basename(bin_abs)
    bin_sha = sha256_file(bin_abs)
    order = scenario_order(1)
    judge_argv = [bin_abs, scenario, arm, str(SEED), scale_token(scale)]
    rec = launch(judge_argv, judge_argv, None, bin_base, bin_sha, scenario,
                 arm, 1, 0, order, False, scale=scale)
    print(f"{FAMILY}_probe: judge OK (exit 0, one JSON line, "
          f"validate_record passed): {scenario}/{arm} seed {SEED} scale "
          f"{scale_token(scale)} ns_per_op={rec['data']['ns_per_op']} "
          f"extras={sorted(set(rec['data']) - set(JUDGE_BASE_KEYS))}",
          flush=True)


def parse_stdout(stdout, where):
    """Exactly one line starting with `{` (non-JSON noise lines would make
    the judge contract ambiguous, so they are NOT tolerated). The parsed
    object is returned COMPLETE — extras included, never stripped."""
    lines = [l for l in stdout.splitlines() if l.strip()]
    jlines = [l for l in lines if l.startswith("{")]
    if len(jlines) != 1 or len(lines) != 1:
        raise SystemExit(f"{where}: expected exactly one stdout JSON line, "
                         f"got {len(lines)} lines ({len(jlines)} JSON)")
    try:
        return json.loads(jlines[0])
    except json.JSONDecodeError as e:
        raise SystemExit(f"{where}: stdout is not one JSON line: {e}")


def validate_record(rec, judge_argv, where):
    """Strict per-launch validation (no launch, safe for selftest records
    and the --probe preflight)."""
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)
    ru = rec["rusage"]
    if not (_num_pos(ru["utime_s"]) or _num_pos(ru["stime_s"])) \
            or ru["utime_s"] + ru["stime_s"] <= 0:
        raise SystemExit(f"{where}: zero wait4 CPU")
    for k in ("minflt", "majflt", "maxrss_kb"):
        if not _nonneg_int(ru[k]) or (k == "maxrss_kb" and ru[k] <= 0):
            raise SystemExit(f"{where}: bad wait4 rusage {k}={ru[k]!r}")
    if rec["argv"] != judge_argv:
        raise SystemExit(f"{where}: judge argv echo mismatch")
    if rec["profiled"]:
        if not rec["perf_data"] or rec["perf_data"] != perf_data_name(
                rec["scenario"], rec["arm"], rec["rep"]):
            raise SystemExit(f"{where}: perf_data {rec['perf_data']!r} must be "
                             f"{perf_data_name(rec['scenario'], rec['arm'], rec['rep'])!r}")
        validate_perf_argv(rec["perf_argv"], judge_argv, rec, where)
    else:
        if rec["perf_data"] is not None or rec["perf_argv"] is not None:
            raise SystemExit(f"{where}: timed records must not carry "
                             f"perf_data/perf_argv")
        if os.path.basename(judge_argv[0]) != rec["bin"]:
            raise SystemExit(f"{where}: bin {rec['bin']!r} must be the "
                             f"basename of the launched binary")
    validate_judge_data(rec["data"], rec, where)


def run(out, bin_path, bin_sha, reps, perf=None, profile_dir=None):
    bin_base = os.path.basename(bin_path)
    profiled = perf is not None
    n = 0
    with open(out, "w", encoding="utf8") as fo:
        for rep in range(1, reps + 1):
            order = scenario_order(rep)
            for scenario in order:
                arms = pair_order(scenario, rep)
                for pos, arm in enumerate(arms):
                    judge_argv = [bin_path, scenario, arm,
                                  str(SEED), scale_token(SCALE)]
                    if profiled:
                        perf_data = perf_data_name(scenario, arm, rep)
                        executed = [perf, "record", "-F", PERF_FREQ,
                                    "-e", "cpu-clock", "--call-graph", "fp",
                                    "-o", os.path.join(profile_dir, perf_data),
                                    "--"] + judge_argv
                    else:
                        perf_data = None
                        executed = judge_argv
                    rec = launch(judge_argv, executed, perf_data, bin_base,
                                 bin_sha, scenario, arm, rep, pos, order,
                                 profiled)
                    fo.write(json.dumps(rec) + "\n")
                    fo.flush()
                    n += 1
            print(f"{FAMILY}_driver{'-profiled' if profiled else ''}: "
                  f"rep {rep}/{reps} done ({n} launches)", flush=True)
    want = reps * len(SCENARIOS) * len(ARMS)
    mode = ("profiled (own perf.data per launch under -e cpu-clock)"
            if profiled else "timed (bare judge, no profiler)")
    print(f"{FAMILY}_driver: wrote {out} ({n} launches = {reps} reps x "
          f"{len(SCENARIOS)} scenarios x 2 paired arms; expect {want}; "
          f"per-cell balanced order by rep parity (8 per arm per position); "
          f"{mode})")
    if n != want:
        raise SystemExit(f"launch count {n} != expected {want}")


def selftest():
    """No-launch self-test: the schedule helpers and their balance
    invariant (REPS=16; per cell each arm exactly 8 times at position 0
    and 8 at position 1), scale_token, and the shared validators
    (validate_record / validate_perf_argv / validate_judge_data) on one
    positive record each plus negative controls. Never spawns anything."""
    import types
    assert REPS == 16, f"REPS must be 16, got {REPS}"
    for rep in range(1, REPS + 1):
        assert sorted(scenario_order(rep)) == sorted(SCENARIOS), \
            "scenario_order must be a rotation of the manifest"
    # Per-cell invariant: rep parity alternates the pair INSIDE EVERY cell,
    # so each arm sits at each position exactly REPS//2 = 8 times.
    for scenario in SCENARIOS:
        counts = {(a, p): 0 for a in ARMS for p in (0, 1)}
        for rep in range(1, REPS + 1):
            arms = pair_order(scenario, rep)
            assert arms == (ARMS if rep % 2 == 1 else ARMS[::-1]), \
                f"{scenario} rep {rep}: pair order must follow rep parity"
            for pos, arm in enumerate(arms):
                counts[(arm, pos)] += 1
        for a in ARMS:
            for p in (0, 1):
                assert counts[(a, p)] == REPS // 2, \
                    f"{scenario}/{a} pos {p}: {counts[(a, p)]} != {REPS // 2}"
    assert scale_token(1.0) == "1" and scale_token(0.25) == "0.25"
    print(f"p320_driver selftest ok: REPS={REPS}, rotation + per-cell "
          f"rep-parity balance (8 per arm per position), scale_token")

    ru = types.SimpleNamespace(ru_utime=0.001, ru_stime=0.001,
                               ru_minflt=60, ru_majflt=0, ru_maxrss=4096)
    bin_abs = "/opt/bin/g1_wild_judge"
    data = {"scenario": "grow64", "arm": "sefer", "seed": SEED,
            "scale": 1.0, "ops": 1000, "ns_per_op": 12.5,
            "peak_rss": 8, "end_rss": 4, "checksum": 7,
            "pool_req": 4, "pool_res": 4, "thp_req": None,
            "thp_res": None, "thp_hinted": 0, "thp_req_applies": False,
            "anon_huge_peak": 0, "anon_huge_end": 0,
            "user_ms": 1.5, "kernel_ms": 0.25, "faults": 100,
            "a_future_extra": {"nested": True}}
    argv = [bin_abs, "grow64", "sefer", str(SEED), scale_token(1.0)]
    rec = build_record("g1_wild_judge", "a" * 64, "grow64", "sefer", 1, 0,
                       scenario_order(1), argv, 0, ru, json.dumps(data), data)
    validate_record(rec, argv, "selftest-timed")
    assert rec["data"]["a_future_extra"] == {"nested": True}, \
        "extras must be preserved verbatim"
    pargv = ["perf", "record", "-F", PERF_FREQ, "-e", "cpu-clock",
             "--call-graph", "fp", "-o", "pd/grow64-sefer.1.perf.data",
             "--"] + argv
    prec = build_record("g1_wild_judge", "a" * 64, "grow64", "sefer", 1, 0,
                        scenario_order(1), argv, 0, ru, json.dumps(data),
                        data, profiled=True,
                        perf_data=perf_data_name("grow64", "sefer", 1),
                        perf_argv=pargv)
    validate_record(prec, argv, "selftest-profiled")
    print("p320_driver selftest ok: validate_record timed+profiled "
          "positives (mandatory subset + known extras typed + unknown "
          "extra allowed/preserved)")

    def negrec(name, mut):
        r = json.loads(json.dumps(prec))
        mut(r)
        try:
            validate_record(r, r["argv"], name)
        except (SystemExit, AssertionError, KeyError) as e:
            print(f"p320_driver selftest ok: {name} rejected "
                  f"({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_driver selftest: {name} was NOT rejected")

    negrec("perf_argv relative judge path",
           lambda r: r["perf_argv"].__setitem__(
               r["perf_argv"].index("--") + 1, "g1_wild_judge"))
    negrec("perf_argv judge basename != record bin",
           lambda r: r["perf_argv"].__setitem__(
               r["perf_argv"].index("--") + 1, "/opt/bin/other_judge"))
    negrec("perf_argv suffix not scenario/arm/seed/scale",
           lambda r: r["perf_argv"].__setitem__(
               r["perf_argv"].index("--") + 2, "mi"))
    negrec("perf_argv -F != requested frequency",
           lambda r: r["perf_argv"].__setitem__(
               r["perf_argv"].index("-F") + 1, "997"))

    # LEGACY acceptance: flag absent + numeric thp_req/thp_res (fixture
    # zeros included) still pass — but are NOT a threshold application.
    legacy = dict(data)
    legacy["thp_req"] = 0
    legacy["thp_res"] = 0
    del legacy["thp_req_applies"]
    validate_judge_data(legacy, rec, "selftest-legacy-thp")
    print("p320_driver selftest ok: legacy THP record (flag absent, "
          "numeric req/res incl. zeros) accepted")

    def negdata(name, data2):
        try:
            validate_judge_data(data2, rec, name)
        except SystemExit as e:
            print(f"p320_driver selftest ok: {name} rejected "
                  f"({str(e).splitlines()[0][:60]})")
            return
        raise SystemExit(f"p320_driver selftest: {name} was NOT rejected")

    d2 = dict(data)
    del d2["checksum"]
    negdata("missing mandatory key", d2)
    d3 = dict(data)
    d3["faults"] = "many"
    negdata("known extra faults with wrong type", d3)
    d4 = dict(data)
    d4["another_future_extra"] = "anything"
    validate_judge_data(d4, rec, "selftest-unknown-extra")
    print("p320_driver selftest ok: validate_judge_data mandatory-subset "
          "+ known-extra typing enforced, unknown extras unconstrained")
    # THP cross-field negatives:
    #  1) applies=false but numeric req/res (must be null) -> rejected
    d5 = dict(data)
    d5["thp_req"], d5["thp_res"] = 0, 0
    negdata("thp applies=false with numeric req/res", d5)
    #  2) applies=true -> rejected for P320 arms (no pool arm)
    d6 = dict(data)
    d6["thp_req_applies"] = True
    negdata("thp applies=true on P320 arm", d6)
    #  3) wrong bool (1 is not a strict bool) -> rejected
    d7 = dict(data)
    d7["thp_req_applies"] = 1
    negdata("thp applies=1 (not strict bool)", d7)
    #  4) applies=false with only ONE null -> rejected
    d8 = dict(data)
    d8["thp_res"] = 1
    negdata("thp applies=false with non-null thp_res", d8)
    #  5) legacy flag absent + non-numeric req/res -> rejected
    d9 = dict(legacy)
    d9["thp_req"] = None
    negdata("legacy thp_req null with flag absent", d9)
    #  5b) legacy flag absent + MISSING req/res -> still accepted
    d9b = dict(legacy)
    del d9b["thp_req"]
    del d9b["thp_res"]
    validate_judge_data(d9b, rec, "selftest-legacy-missing-req-res")
    print("p320_driver selftest ok: legacy THP record (flag absent, req/res "
          "keys missing entirely) accepted")
    #  5c) explicit present-null flag -> rejected (never conflated with
    #      the legacy flag-absent shape)
    d11 = dict(data)
    d11["thp_req_applies"] = None
    negdata("thp applies=null (explicit JSON null flag)", d11)
    #  5d) applies=false with a req/res key MISSING -> rejected (both keys
    #      must be PRESENT and exactly None)
    d12 = dict(data)
    del d12["thp_req"]
    negdata("thp applies=false with thp_req key missing", d12)
    #  6) thp_hinted negative -> rejected
    d10 = dict(data)
    d10["thp_hinted"] = -1
    negdata("negative thp_hinted", d10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true",
                    help="no-launch self-test of the schedule helpers and "
                         "the shared validators")
    ap.add_argument("--probe", action="store_true",
                    help="PREFLIGHT: spawn exactly ONE real judge, build a "
                         "record and validate it with the campaign's "
                         "validate_record (no campaign file, no perf)")
    ap.add_argument("--bin", help="path to the judge binary (absolute; only "
                                  "the basename is recorded)")
    ap.add_argument("--out", help="raw JSONL output path (campaign modes)")
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--scenario", default="grow64",
                    help="probe scenario (default grow64)")
    ap.add_argument("--arm", default="sefer",
                    help="probe arm (default sefer)")
    ap.add_argument("--scale", type=float, default=SCALE,
                    help="probe scale (default 1.0; the workflow preflight "
                         "uses 0.25)")
    ap.add_argument("--perf", help="perf binary: PROFILED mode — wrap every "
                                   "launch in `perf record -e cpu-clock "
                                   "--call-graph fp` with its own perf.data")
    ap.add_argument("--profile-dir", help="directory for the per-launch "
                                          "perf.data files (profiled mode)")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if args.probe:
        if not args.bin:
            ap.error("--probe requires --bin")
        if not os.path.isfile(args.bin):
            raise SystemExit(f"{args.bin}: not a file")
        if args.scenario not in SCENARIOS or args.arm not in ARMS \
                or not (_num_pos(args.scale)):
            raise SystemExit("--probe: bad scenario/arm/scale")
        probe(args.bin, args.scenario, args.arm, args.scale)
        return
    if bool(args.perf) != bool(args.profile_dir):
        ap.error("--perf and --profile-dir must be given together "
                 "(profiled mode) or both omitted (timed mode)")
    if not args.bin or not args.out:
        ap.error("--bin and --out are required")
    if args.reps <= 0:
        raise SystemExit("--reps must be positive")
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    bin_abs = os.path.abspath(args.bin)
    if args.perf and not os.path.isfile(args.perf):
        raise SystemExit(f"{args.perf}: not a file")
    if args.profile_dir:
        os.makedirs(args.profile_dir, exist_ok=True)
    run(args.out, bin_abs, sha256_file(bin_abs), args.reps,
        perf=os.path.abspath(args.perf) if args.perf else None,
        profile_dir=args.profile_dir)


if __name__ == "__main__":
    main()
