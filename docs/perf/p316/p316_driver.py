#!/usr/bin/env python3
"""P316 THP min-cost driver for the `g1_wild_judge` binary (task #316, chunk 2).

Cargo-free, dependency-free, git-free: Python 3 standard library only, no
cargo, no git calls, no shell. Every child is launched via `os.posix_spawn`
and reaped with `os.wait4` (rusage), child stdout/stderr captured in temp
files, and each launch produces EXACTLY ONE JSONL record written and flushed
in launch order — THE FILE ORDER IS THE ACTUAL LAUNCH ORDER (preserved in the
gzip raw output and enforced by the reducer).

Invocation contract (ONE mode per invocation):
    python3 p316_driver.py --mode madvise|always --bin <g1_wild_judge>
                           --out raw.jsonl.gz --commit <sha|ref>
                           --compiler <rustc -vV line> [--append]
Grid per invocation: 5 scenarios (`wild`, `phase`, `large`, `grow64`,
`growmix`) x 8 repetitions x 4 arms (`sefer`, `sefer_thp2`, `sefer_thp4`,
`mi`) = 160 child processes; two invocations (one per mode, `--append` on
the second) produce the full 320-launch dataset. Always seed=1 scale=1,
argv `[<bin>, <scenario>, <arm>, "1", "1"]` (argv[0] is the FULL binary
path), one child per record. No WJ_* environment knobs are set; the ONLY
exception is the smaps snapshot capture: for the `wild` and `phase`
scenarios, repetition 1, EVERY arm is launched with
`G1_SMAPS_SNAPSHOT=1` and `G1_SMAPS_OUT=<out_dir>/smaps/<mode>_<scenario>
_<arm>_slot<slot_pos>_try<attempt>.json` (the smaps directory is created
by the driver; the name is UNIQUE per capture launch via slot_pos and a
per-invocation attempt counter and contains no secrets); every other
child gets both variables explicitly UNSET. Immediately before such a
launch the driver REMOVES any pre-existing file at the exact target path,
so after the launch the file can only have been created by THIS child
(a stale snapshot from a previous run/attempt can never be accepted);
the file is then REQUIRED to exist (error if missing) and the driver
strictly validates the bounded one-line JSON schema of
`examples/g1_wild_judge/smaps.rs` and stores it in the record's
`smaps_snapshot`; pre-existing/unexpected files elsewhere are ignored.

THP sysfs handling (READ-ONLY, honest-or-nothing):
  The driver NEVER WRITES to sysfs — no sysfs writes at all in Python.
  Immediately before the launches of the invocation it reads
  `/sys/kernel/mm/transparent_hugepage/enabled` once and parses the ACTIVE
  token via the shared `parse_active_mode(line)` (exactly ONE bracketed
  token, whitelist-checked). The FULL RAW LINE is preserved verbatim in
  every record (`sysfs_raw`) and in machine.txt. The requested `--mode` is
  NOT asserted to be established: a requested/actual mismatch is never an
  abort. Every record carries `mode` = the ACTUAL active mode,
  `requested_mode` = the requested one and `mode_mismatch` (bool); the
  reducer rejects mismatched records and the report uses the actual `mode`.

Record shell metadata per launch: family `p316`, mode (actual), requested_mode,
mode_mismatch, sysfs_raw, scenario, rep, arm, pos (0..3 within the group),
slot_pos (0..159 = 4*g + pos within the invocation), order
(",".join(rotation row)), `bin` = basename of the binary, `argv0_basename` =
basename of argv[0] (both basenames; the launch path itself remains full in
argv[0]), `bin_sha256` = sha256 of the binary ACTUALLY launched (single
binary; exactly one sha overall), exit, rusage, stdout, and optional
stderr/smaps_snapshot.

Record construction is split so the reducer selftest can reuse it:
  - `make_record(...)` is importable and SIDE-EFFECT-FREE: it builds the
    exact outer shell record (all metadata above, raw stdout, optional
    stderr/smaps_snapshot). It performs NO parsing and NO validation.
  - `validate_child(rec, where)` parses the single JSON line from
    rec["stdout"] and stores it as rec["data"] plus rec["n_result_lines"],
    then enforces the full child contract and the activation oracle.
  - `build_record(...)` is the convenience builder for the reducer selftest:
    it calls make_record with an absolute argv path and a fixture JSON
    string, then runs validate_child, returning a fully-formed record with
    data/n_result_lines set. Since JSON parsing lives in validate_child,
    make_record intentionally stores only stdout and shell metadata.

Schedule / rotation arithmetic (explicit):
  Groups are the 40 (scenario, rep) triples of one invocation, indexed
  g = scenario_idx*REPS + (rep-1) in the fixed orders scenarios
  (wild, phase, large, grow64, growmix), rep 1..8. Each cell (scenario) of
  8 reps runs TWO Williams squares of 4 reps each: reps 1..4 launch one row
  each of the canonical balanced Williams square (rows in order 0..3), and
  reps 5..8 launch the SAME square ROW-PERMUTED deterministically from
  SEED=1 (`random.Random(SEED).shuffle` over (0,1,2,3), computed ONCE and
  reused for every cell). Both squares are the canonical balanced design
  for n=4: the first row alternates low/high of the source order (0, 3, 1,
  2) and each subsequent row adds 1 mod 4. Every row is a permutation of
  the 4 arms, so within each square's ROW DESIGN every ORDERED pair of
  distinct arms occurs exactly once as an ADJACENT (predecessor, successor)
  step across the rows' arm positions; across the 8 reps of every cell each
  square's rows appear exactly once, so every ordered pair occurs exactly
  TWICE per cell. Each arm appears exactly 10 times in every position per
  invocation — zero positional bias, provable and asserted at startup. The
  reducer INDEPENDENTLY recomputes the same square pair and permutation
  from SEED (it never consumes the driver's row values for validation) and
  rejects any deviation.

Child stdout contract: the binary may print `RESULT k=v` diagnostic lines
(build-feature gated) but MUST print exactly one JSON object line with the
echoes scenario/arm/seed=1/scale=1, finite positive ns_per_op, non-negative
integer counters (checksum is the integer workload sum, IDENTICAL for the 4
arms of one group — same seeded op stream) and, for the THP arms only, the
top-level `thp_config` object with the p313 shape
  {requested, resolved, process, config_conflicts_delta,
   tuple_conflicts_delta, advised_bytes_delta, charged_bytes_delta}
where each tuple is {mode, min_bytes, budget_bytes, gradient} for the
backward-compatible sefer_thp2/4 arms, with extent/origins appended only for
sefer_rm1/4. Top-level thp_config optionally carries a non-negative integer
policy_version; no other keys are permitted.
(sefer_thp2: Always @ 2 MiB, sefer_thp4: Always @ 4 MiB, budget 0).
Non-THP arms must NOT carry the `thp_config` key at all.

Top-level `thp_req`/`thp_res` are NOT unconditional numeric values for P316:
the new producer emits `thp_req=null, thp_res=null` together with
`thp_req_applies=false` on EVERY P316 arm (sefer, sefer_thp2, sefer_thp4,
mi — none of them is `sefer_pool`, so the THP request never applies). Those
nulls are schema fields, not O2 (threshold) evidence; the nested `thp_config`
tuple above remains the P316 THP config evidence.

Activation oracle (mirror of the reducer's `ACTIVATION_ARMS`): for cells
where the workload is guaranteed to produce fresh THP-eligible allocations
at seed=1 scale=1 (`large`: both THP arms; `wild`: `sefer_thp2` only, since
sizes are log-uniform in [1 MiB, 4 MiB) so 4 MiB is never reached), the
`advised_bytes_delta` of that THP arm MUST be > 0 — the driver itself
asserts this in `validate_child`, not only the reducer. The driver also
records the requested/actual mode mismatch metadata (see above).

Writes `<out>` (gzip JSONL; appended to when `--append` is given) and
`machine.txt` next to it: a shared identity block (host, commit, compiler,
cpu, exactly one `binary sha256` line) followed by a per-mode block using
keys `THP requested <mode>`, `THP read <mode>` (full raw sysfs line),
`THP actual <mode>` and `THP mismatch <mode>` (lowercase true|false).
`--append` requires both files to exist, the identity block to match
exactly, and the existing requested modes to be exactly ["madvise"].
"""
import argparse
import gzip
import hashlib
import itertools
import json
import os
import random
import socket
import sys
import tempfile

MODES = ("madvise", "always")
SCENARIOS = ("wild", "phase", "large", "grow64", "growmix")
ARMS = ("sefer", "sefer_thp2", "sefer_thp4", "mi")
REPS = 8
SEED = 1
SCALE = 1
GROUPS = len(SCENARIOS) * REPS                  # 40
LAUNCHES = GROUPS * len(ARMS)                   # 160 per invocation
THP_SYSFS = "/sys/kernel/mm/transparent_hugepage/enabled"
# Whitelist of acceptable ACTIVE tokens in the sysfs file.
THP_ACTIVE_TOKENS = ("always", "madvise", "never")
# Standard balanced Williams 4-row square over the fixed source ARMS
# (indices into ARMS): first row alternates low/high (0, 3, 1, 2), each
# following row adds 1 mod 4. Within the square's ROW DESIGN every ordered
# pair of distinct arms occurs exactly once as an adjacent
# (predecessor, successor) step — the canonical balanced design for n=4.
WILLIAMS_SQUARE = ((0, 3, 1, 2),
                   (1, 0, 2, 3),
                   (2, 1, 3, 0),
                   (3, 2, 0, 1))
# SECOND Williams square: the SAME square with its ROWS permuted
# deterministically from SEED=1 (shuffled ONCE here and reused for every
# (mode, scenario) cell). Reps 1..4 of every cell use WILLIAMS_SQUARE rows
# in order; reps 5..8 use the row-permuted second square. Each row of each
# square is used exactly once per cell, preserving each row exactly once
# per square and the balanced twice-per-cell ordered-adjacency property.
SECOND_SQUARE_ROW_PERM = list(range(len(WILLIAMS_SQUARE)))
random.Random(SEED).shuffle(SECOND_SQUARE_ROW_PERM)
SECOND_SQUARE_ROW_PERM = tuple(SECOND_SQUARE_ROW_PERM)
WILLIAMS_SQUARES = (WILLIAMS_SQUARE,
                    tuple(WILLIAMS_SQUARE[k] for k in SECOND_SQUARE_ROW_PERM))


def williams_row(g_local):
    """Row (tuple of ARMS indices) for invocation-local group index
    `g_local` = scenario_idx*REPS + (rep-1): reps 1..4 (first half of the
    cell) take WILLIAMS_SQUARE rows 0..3 in order; reps 5..8 take the
    SEED=1 row-permuted second square rows 0..3 in order."""
    r8 = g_local % REPS
    return WILLIAMS_SQUARES[r8 // (REPS // 2)][r8 % (REPS // 2)]

# Base JSON fields every g1_wild_judge stdout object must carry (exact set
# modulo the optional build-feature extras and `thp_config` below).
BASE_JSON_FIELDS = ("scenario", "arm", "seed", "scale", "ops", "ns_per_op",
                    "peak_rss", "end_rss", "checksum", "pool_req", "pool_res",
                    "thp_req", "thp_res", "thp_hinted", "anon_huge_peak",
                    "anon_huge_end", "user_ms", "kernel_ms", "faults",
                    "smaps_errors")
# Build-feature-gated extras: whichever subset appears must be IDENTICAL in
# every record of the run (single binary, one feature set).
OPTIONAL_JSON_FIELDS = ("thp_req_applies",
                        "seg_reserved", "seg_released", "config_conflicts",
                        "p222_pool_req", "p222_pool_res",
                        "p222_adaptive_ceiling_req",
                        "p222_adaptive_ceiling_resolved",
                        "p222_reuse_delta", "p222_pool_after_partial_shrink",
                        "p222_post_shrink_rss_kib",
                        "p222_seg_reserved_delta", "p222_seg_released_delta",
                        "lane_second_chance", "tier1_hits", "tier1_misses")
THP_CONFIG_KEYS = ("requested", "resolved", "process", "config_conflicts_delta",
                   "tuple_conflicts_delta", "advised_bytes_delta",
                   "charged_bytes_delta")
THP_TUPLE_OLD_KEYS = frozenset(("mode", "min_bytes", "budget_bytes", "gradient"))
THP_TUPLE_KEYS = THP_TUPLE_OLD_KEYS | frozenset(("extent", "origins"))
THP_CONFIG_OLD_KEYS = frozenset(THP_CONFIG_KEYS)
THP_ARM_MIN_BYTES = {"sefer_thp2": 2 << 20, "sefer_thp4": 4 << 20}
# Activation oracle, EXACT mirror of the reducer's ACTIVATION_ARMS: cells
# whose workload MUST produce fresh THP-eligible allocations at seed=1
# scale=1 must show advised_bytes_delta > 0 (large: both THP arms; wild:
# only sefer_thp2 — sizes are log-uniform in [1 MiB, 4 MiB), so 4 MiB is
# never reached; phase/grow64/growmix are not asserted).
ACTIVATION_ARMS = {"large": ("sefer_thp2", "sefer_thp4"),
                   "wild": ("sefer_thp2",)}


def die(msg):
    raise SystemExit(f"p316_driver: {msg}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_active_mode(line):
    """Shared sysfs parser: return the ACTIVE token of one raw line.

    The line must contain EXACTLY ONE bracketed token `[...]`; the token
    must be in the THP_ACTIVE_TOKENS whitelist. Raises SystemExit with a
    precise message otherwise. Never writes anything; never strips or
    alters the line (callers preserve the full raw line verbatim).
    """
    if line.count("[") != 1 or line.count("]") != 1:
        die(f"{THP_SYSFS}: expected exactly one bracketed [token], "
            f"got {line!r}")
    begin, end = line.index("["), line.index("]")
    if end < begin:
        die(f"{THP_SYSFS}: malformed line {line!r}")
    active = line[begin + 1:end]
    if active not in THP_ACTIVE_TOKENS:
        die(f"{THP_SYSFS}: active token {active!r} not in "
            f"{THP_ACTIVE_TOKENS} (line {line!r})")
    return active


def read_thp_active():
    """Read the sysfs file once (READ-ONLY) and return (raw_line, active).

    The raw line is preserved exactly as read (full line, verbatim)."""
    try:
        with open(THP_SYSFS, "r", encoding="utf8") as f:
            line = f.readline()
    except OSError as e:
        die(f"cannot read {THP_SYSFS}: {e}")
    return line, parse_active_mode(line)


def check_schedule():
    """Compute and assert the two-square rotation arithmetic above."""
    half = REPS // 2
    pos_count = {(a, p): 0 for a in ARMS for p in range(4)}
    freq = {(sq, r): 0 for sq in range(2) for r in range(4)}
    for g in range(GROUPS):
        r8 = g % REPS
        sq, r = r8 // half, r8 % half
        freq[(sq, r)] += 1
        for pos, arm_idx in enumerate(williams_row(g)):
            pos_count[(ARMS[arm_idx], pos)] += 1
    # Per-cell (scenario) checks, local to every cell of 8 reps:
    #  - TWO-SQUARE COMPLETENESS: each square contributes each of its 4 rows
    #    exactly once (each row is a permutation of the 4 arms, verified by
    #    the adjacency check below never seeing a self-pair);
    #  - POSITIONAL BALANCE: every arm occupies every position exactly twice;
    #  - ROW-DESIGN ADJACENCY BALANCE: across the 8 rows' ADJACENT ARM
    #    POSITIONS (the within-row sequences, NOT predecessor/successor over
    #    repetitions) every ORDERED pair of distinct arms occurs exactly
    #    TWICE — once per square.
    distinct = [(a, b) for a in ARMS for b in ARMS if a != b]
    for si, scenario in enumerate(SCENARIOS):
        rows = [williams_row(si * REPS + rp) for rp in range(REPS)]
        for sq in range(2):
            cell = rows[sq * half:(sq + 1) * half]
            if sorted(cell) != sorted(WILLIAMS_SQUARE):
                die(f"schedule: scenario {scenario}: square {sq} rows "
                    f"{cell!r} are not each of the 4 rows exactly once")
        cell_pos = {(a, p): 0 for a in ARMS for p in range(4)}
        pair_count = {}
        for row in rows:
            if sorted(row) != [0, 1, 2, 3]:
                die(f"schedule: scenario {scenario}: row {row!r} is not a "
                    f"permutation of the 4 arms")
            for pos, arm_idx in enumerate(row):
                cell_pos[(ARMS[arm_idx], pos)] += 1
            for j in range(3):
                key = (ARMS[row[j]], ARMS[row[j + 1]])
                pair_count[key] = pair_count.get(key, 0) + 1
        for arm in ARMS:
            for p in range(4):
                if cell_pos[(arm, p)] != 2:
                    die(f"schedule: scenario {scenario}: arm {arm} position "
                        f"{p} count {cell_pos[(arm, p)]} != 2 per cell")
        for pair in distinct:
            c = pair_count.get(pair, 0)
            if c != 2:
                die(f"schedule: scenario {scenario}: ordered row-design "
                    f"adjacency {pair} occurs {c} times, expected 2")
        extra = set(pair_count) - set(distinct)
        if extra:
            die(f"schedule: scenario {scenario}: unexpected arm pairs "
                f"{sorted(extra)}")
    # 40 groups = 5 scenario cells x 8 reps: every (square, row) slot is
    # filled exactly once per cell, i.e. GROUPS // 8 = 5 times per invocation.
    for (sq, r), c in freq.items():
        if c != GROUPS // (2 * 4):
            die(f"schedule: square {sq} row {r} used {c} times, expected "
                f"{GROUPS // (2 * 4)}")
    for arm in ARMS:
        for pos in range(4):
            c = pos_count[(arm, pos)]
            if c != GROUPS // 4:
                die(f"schedule: arm {arm} position {pos} count {c} != "
                    f"{GROUPS // 4} (Williams square must be exactly "
                    f"position-balanced)")
    return pos_count


def make_record(*, argv, bin_sha256, requested_mode, actual_mode, sysfs_raw,
                scenario, rep, arm, pos, slot_pos, order, exit_code, rusage,
                stdout, stderr=None, smaps_snapshot=None):
    """Build the exact outer shell record for one launch. Importable and
    SIDE-EFFECT-FREE: no parsing, no validation, no I/O.

    `argv` is the argv actually passed to the child (argv[0] = full binary
    path). `mode` is the ACTUAL active sysfs mode (never the requested one);
    the requested mode travels in `requested_mode` with `mode_mismatch`
    flagging any difference. `sysfs_raw` is the FULL raw sysfs line.
    JSON parsing deliberately lives in validate_child, so this function
    stores only stdout (and optional stderr/smaps_snapshot) plus shell
    metadata; run validate_child afterwards to attach `data` and
    `n_result_lines`, or use build_record for a one-call fixture builder."""
    rec = {
        "family": "p316",
        "mode": actual_mode,
        "requested_mode": requested_mode,
        "mode_mismatch": actual_mode != requested_mode,
        "sysfs_raw": sysfs_raw,
        "scenario": scenario,
        "rep": rep,
        "arm": arm,
        "pos": pos,
        "slot_pos": slot_pos,
        "order": order,
        "bin": os.path.basename(argv[0]),
        "argv0_basename": os.path.basename(argv[0]),
        "argv": list(argv),
        "bin_sha256": bin_sha256,
        "exit": exit_code,
        "rusage": dict(rusage),
        "stdout": stdout,
    }
    if stderr is not None:
        rec["stderr"] = stderr
    if smaps_snapshot is not None:
        rec["smaps_snapshot"] = smaps_snapshot
    return rec


def build_record(*, argv, stdout, requested_mode, actual_mode, sysfs_raw,
                 scenario, rep, arm, pos, slot_pos, order, bin_sha256,
                 exit_code=0, rusage=None, stderr=None, smaps_snapshot=None):
    """Convenience builder for the reducer selftest: make_record + full
    validation in one call. Pass the ABSOLUTE argv path and the fixture
    JSON line (the exact stdout the fixture binary would print); returns
    the complete outer record with `data` and `n_result_lines` set."""
    ru = rusage if rusage is not None else {
        "utime_s": 0.0, "stime_s": 0.0, "minflt": 0, "maxrss_kb": 0}
    rec = make_record(
        argv=argv, bin_sha256=bin_sha256, requested_mode=requested_mode,
        actual_mode=actual_mode, sysfs_raw=sysfs_raw, scenario=scenario,
        rep=rep, arm=arm, pos=pos, slot_pos=slot_pos, order=order,
        exit_code=exit_code, rusage=ru, stdout=stdout, stderr=stderr,
        smaps_snapshot=smaps_snapshot)
    validate_child(rec, "p316_builder")
    return rec


SMAPS_ENV = ("G1_SMAPS_SNAPSHOT", "G1_SMAPS_OUT")
# Cells where ONE repetition (rep 1) is launched with the smaps snapshot
# capture flag (see examples/g1_wild_judge/smaps.rs); every arm of the cell
# is captured, other launches get the variables explicitly UNSET.
SMAPS_SCENARIOS = ("wild", "phase")
SMAPS_REP = 1
# Exact one-line JSON snapshot schema produced by smaps.rs::write_out.
SMAPS_JSON_KEYS = ("version", "anon_huge_pages_total_kib", "rss_total_kib",
                   "vma_count", "top_vmas")
SMAPS_TOP_N = 8


def parse_smaps_snapshot(text, where):
    """Strictly validate and return one smaps snapshot (JSON object from the
    exact bounded schema of examples/g1_wild_judge/smaps.rs): exactly the
    keys {version, anon_huge_pages_total_kib, rss_total_kib, vma_count,
    top_vmas}; version == 1; the three counters are non-negative integers;
    top_vmas is a list of at most 8 entries, each a 4-element list
    ["<hex>-<hex>", size_kib, rss_kib, anon_huge_kib]."""
    try:
        snap = json.loads(text)
    except json.JSONDecodeError as e:
        die(f"{where}: smaps snapshot JSON: {e}")
    if not isinstance(snap, dict) or set(snap) != set(SMAPS_JSON_KEYS):
        die(f"{where}: smaps snapshot keys must be exactly {SMAPS_JSON_KEYS}")
    if snap["version"] != 1:
        die(f"{where}: smaps snapshot version {snap['version']!r} != 1")
    for k in ("anon_huge_pages_total_kib", "rss_total_kib", "vma_count"):
        if not _nonneg_int(snap[k]):
            die(f"{where}: smaps snapshot {k}={snap[k]!r} must be a "
                f"non-negative integer")
    tv = snap["top_vmas"]
    if not isinstance(tv, list) or len(tv) > SMAPS_TOP_N:
        die(f"{where}: smaps snapshot top_vmas must be a list of at most "
            f"{SMAPS_TOP_N} entries")
    for e in tv:
        if not (isinstance(e, list) and len(e) == 4
                and isinstance(e[0], str) and "-" in e[0]
                and all(_nonneg_int(x) for x in e[1:])):
            die(f"{where}: smaps snapshot top_vmas entry {e!r} must be "
                f"[\"<hex>-<hex>\", size_kib, rss_kib, anon_huge_kib]")
    return snap


def launch(argv, env):
    """posix_spawn + wait4 one child; stdout/stderr into temp files, no shell.
    `env` is the FULL environment of the child (os.environ possibly plus the
    smaps capture variables, or with them removed — never inherited by
    accident from the parent)."""
    fd_out, p_out = tempfile.mkstemp(prefix="p316_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p316_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, env,
            file_actions=[
                (os.POSIX_SPAWN_OPEN, 1, p_out,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                (os.POSIX_SPAWN_OPEN, 2, p_err,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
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
    return exit_code, ru, out_text, err_text


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def validate_child(rec, where):
    """Validate one child launch: exit 0, exactly one JSON object stdout
    (extra non-empty lines must be `RESULT k=v` diagnostics), echoes
    scenario/arm/seed=1/scale=1, strict field types, thp_config present iff
    the arm is a THP arm; and the activation oracle: for (scenario, arm)
    cells in ACTIVATION_ARMS, thp_config.advised_bytes_delta must be > 0.
    Parses the single JSON line from rec["stdout"] into rec["data"] and
    records the RESULT-line count as rec["n_result_lines"]. NOTE: this
    function does NOT re-validate the requested/actual mode mismatch — a
    mismatch is metadata (rec["mode_mismatch"]), never a driver abort; the
    reducer rejects mismatched records."""
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: "
                         f"{rec.get('stderr', '')[-2000:]}\n")
        die(f"{where}: nonzero child exit")
    nonempty = [l for l in rec["stdout"].split("\n") if l.strip()]
    json_lines, result_lines = [], 0
    for l in nonempty:
        if l.startswith("RESULT ") and "=" in l:
            result_lines += 1
            continue
        json_lines.append(l)
    if len(json_lines) != 1:
        die(f"{where}: stdout must hold exactly one JSON object line, "
            f"got {len(json_lines)} (plus {result_lines} RESULT lines)")
    try:
        data = json.loads(json_lines[0])
    except json.JSONDecodeError as e:
        die(f"{where}: stdout JSON: {e}")
    if not isinstance(data, dict):
        die(f"{where}: stdout JSON is not an object")
    rec["data"] = data
    rec["n_result_lines"] = result_lines
    for k in BASE_JSON_FIELDS:
        if k not in data:
            die(f"{where}: JSON missing field {k}")
    if data["scenario"] != rec["scenario"]:
        die(f"{where}: scenario echo {data['scenario']!r}")
    if data["arm"] != rec["arm"]:
        die(f"{where}: arm echo {data['arm']!r}")
    if data["seed"] != SEED:
        die(f"{where}: seed {data['seed']!r} != {SEED}")
    if not (isinstance(data["scale"], (int, float))
            and not isinstance(data["scale"], bool) and data["scale"] == SCALE):
        die(f"{where}: scale {data['scale']!r} != {SCALE}")
    if not (_nonneg_int(data["ops"]) and data["ops"] > 0):
        die(f"{where}: ops {data['ops']!r} must be a positive integer")
    nspo = data["ns_per_op"]
    if not (isinstance(nspo, (int, float)) and not isinstance(nspo, bool)
            and nspo > 0 and nspo != float("inf") and nspo == nspo):
        die(f"{where}: ns_per_op {nspo!r} must be finite and positive")
    # ── thp_req/thp_res/thp_req_applies schema (strict, fail-closed) ──
    # g1_wild_judge compatibility: key order is legacy-retained and
    # thp_req/thp_res/thp_hinted are always emitted; the appended
    # thp_req_applies flag discriminates legacy vs new schema. These
    # fields are generic schema checks, NOT the thp_config O2 oracle and
    # NOT P316 scoring inputs.
    if "thp_req_applies" not in data:
        # Legacy schema (flag ABSENT): thp_req/thp_res must both be
        # non-negative ints; no applicability is inferred.
        if not (_nonneg_int(data["thp_req"]) and _nonneg_int(data["thp_res"])):
            die(f"{where}: legacy thp_req={data['thp_req']!r}/thp_res={data['thp_res']!r} "
                f"must be non-negative integers (bools excluded)")
    else:
        applies = data["thp_req_applies"]
        if not isinstance(applies, bool):
            die(f"{where}: thp_req_applies={applies!r} must be a bool")
        # Explicit membership checks: applies=false requires thp_req/thp_res
        # to be PRESENT keys (a missing key is absence, never JSON null).
        for k in ("thp_req", "thp_res"):
            if k not in data:
                die(f"{where}: thp_req_applies present requires {k} to be "
                    f"a PRESENT key (missing keys are never JSON null)")
        req, res = data["thp_req"], data["thp_res"]
        if applies is False:
            # Not applied: req/res must both be JSON null.
            if req is not None or res is not None:
                die(f"{where}: thp_req_applies=false requires thp_req/thp_res "
                    f"null, got {req!r}/{res!r}")
        else:
            # P316 judge arms are ONLY sefer/sefer_thp2/sefer_thp4/mi —
            # never sefer_pool — so thp_req_applies=true is IMPOSSIBLE here
            # and must be rejected outright (fail closed, before any
            # req/res matching is even considered).
            die(f"{where}: thp_req_applies=true is impossible for P316 arms "
                f"(no sefer_pool arm exists); got {applies!r}")
    for k in ("peak_rss", "end_rss", "anon_huge_peak", "anon_huge_end",
              "checksum", "pool_req", "pool_res",
              "thp_hinted", "user_ms", "kernel_ms", "faults"):
        if not _nonneg_int(data[k]):
            die(f"{where}: {k}={data[k]!r} must be a non-negative integer "
                f"(bools excluded)")
    extras = sorted(set(data) - set(BASE_JSON_FIELDS) - {"thp_config"})
    unknown = [k for k in extras if k not in OPTIONAL_JSON_FIELDS]
    if unknown:
        die(f"{where}: unexpected JSON fields {unknown}")
    rec["extra_fields"] = extras
    # thp_config: present (and strict) for THP arms; the key must not exist
    # at all for sefer/mi.
    tc = data.get("thp_config")
    if rec["arm"] in THP_ARM_MIN_BYTES:
        if not isinstance(tc, dict) or set(tc) not in (
                set(THP_CONFIG_OLD_KEYS), set(THP_CONFIG_OLD_KEYS) | {"policy_version"}):
            die(f"{where}: thp_config keys must be exactly {THP_CONFIG_KEYS} with optional policy_version")
        if "policy_version" in tc and not _nonneg_int(tc["policy_version"]):
            die(f"{where}: thp_config.policy_version must be a non-negative integer")
        grads = []
        for kk in ("requested", "resolved", "process"):
            t = tc[kk]
            if not isinstance(t, dict) or set(t) not in (
                    set(THP_TUPLE_OLD_KEYS), set(THP_TUPLE_KEYS)):
                die(f"{where}: thp_config.{kk} keys must be exactly the old four-key or new six-key tuple")
            has_extent_origins = set(t) == set(THP_TUPLE_KEYS)
            if t["mode"] != "Always":
                die(f"{where}: thp_config.{kk}.mode must be 'Always', "
                    f"got {t['mode']!r}")
            if not _nonneg_int(t["min_bytes"]) \
                    or t["min_bytes"] != THP_ARM_MIN_BYTES[rec["arm"]]:
                die(f"{where}: thp_config.{kk}.min_bytes must be "
                    f"{THP_ARM_MIN_BYTES[rec['arm']]} for {rec['arm']}")
            if not _nonneg_int(t["budget_bytes"]) or t["budget_bytes"] != 0:
                die(f"{where}: thp_config.{kk}.budget_bytes must be 0")
            if not isinstance(t["gradient"], str) or not t["gradient"]:
                die(f"{where}: thp_config.{kk}.gradient must be non-empty")
            if has_extent_origins and (t["extent"] != "PayloadPrefix" or t["origins"] != "Both"):
                die(f"{where}: thp_config.{kk} extent/origins must be PayloadPrefix/Both")
            grads.append(t["gradient"])
        if len(set(grads)) != 1:
            die(f"{where}: thp_config gradients differ: {grads!r}")
        # The binary already refuses requested != resolved / process !=
        # resolved / nonzero conflicts; the driver re-checks so a bad binary
        # can NEVER produce an accepted record.
        for kk in ("requested", "resolved", "process"):
            if tc[kk] != tc["requested"]:
                die(f"{where}: thp_config.{kk} != requested")
        for kk in ("config_conflicts_delta", "tuple_conflicts_delta"):
            if not _nonneg_int(tc[kk]) or tc[kk] != 0:
                die(f"{where}: thp_config.{kk} must be 0, got {tc[kk]!r}")
        for kk in ("advised_bytes_delta", "charged_bytes_delta"):
            if not _nonneg_int(tc[kk]):
                die(f"{where}: thp_config.{kk} must be non-negative")
        # Activation oracle: the workload must have advised something.
        if rec["arm"] in ACTIVATION_ARMS.get(rec["scenario"], ()) \
                and tc["advised_bytes_delta"] <= 0:
            die(f"{where}: activation oracle violated: scenario "
                f"{rec['scenario']!r} arm {rec['arm']!r} must have "
                f"advised_bytes_delta > 0, got {tc['advised_bytes_delta']!r}")
    elif "thp_config" in data:
        die(f"{where}: thp_config must not be present for arm {rec['arm']!r}")


def machine_identity_lines(host, commit, compiler, cpu, bin_sha):
    """Machine identity block: host, commit, compiler, cpu and EXACTLY ONE
    `binary sha256` line. Identical for both mode invocations of a run."""
    return [
        f"Host: {host}",
        f"Commit: {commit}",
        f"Compiler: {compiler}",
        f"CPU: {cpu}",
        f"binary sha256: {bin_sha}",
    ]


def machine_mode_lines(requested_mode, sysfs_raw, actual_mode, mode_mismatch):
    """Per-mode block, keyed by the requested mode; the raw line is preserved
    verbatim (minus the trailing newline). Boolean is lowercase JSON-style
    `true|false`."""
    return [
        f"THP requested {requested_mode}: {requested_mode}",
        # Only the terminal newline is removed (sysfs is one line); the rest
        # of the raw line is preserved verbatim, as in the records.
        f"THP read {requested_mode}: {sysfs_raw.rstrip(chr(13) + chr(10))}",
        f"THP actual {requested_mode}: {actual_mode}",
        f"THP mismatch {requested_mode}: "
        f"{'true' if mode_mismatch else 'false'}",
    ]


def verify_append(out_path, machine_path, identity):
    """`--append` preconditions: BOTH the gzip out file and machine.txt must
    already exist; the recorded identity block (host, commit, compiler, cpu,
    the single `binary sha256` line) must match the current invocation
    EXACTLY; and the set of already-recorded requested modes must be exactly
    ["madvise"] (the second invocation is always the `always` cell — a
    duplicated or reordered mode set is rejected, never silently appended)."""
    for path in (out_path, machine_path):
        if not os.path.isfile(path):
            die(f"--append: {path} does not exist (append only onto a "
                f"completed first invocation)")
    with open(machine_path, "r", encoding="utf8") as f:
        existing = f.read().splitlines()
    if existing[:len(identity)] != identity:
        die("--append: machine.txt identity block (host/commit/compiler/cpu/"
            "binary sha256) does not match this invocation")
    modes = []
    for l in existing:
        if l.startswith("THP requested ") and ":" in l:
            modes.append(l.split(":", 1)[0].split()[2])
    if modes != ["madvise"]:
        die(f"--append: existing machine modes {modes!r} must be exactly "
            f"['madvise']")
    # Raw gzip validation: refuse to append onto an arbitrary/corrupt raw.
    # The existing file must hold EXACTLY the 160 records of the first
    # (madvise) invocation: slot_pos 0..159 each exactly once, one binary
    # sha256 across all records. Mode mismatches are allowed here and are
    # left for the reducer to hard-reject before reporting.
    try:
        with gzip.open(out_path, "rt", encoding="utf8") as f:
            recs = [json.loads(l) for l in f if l.strip()]
    except (OSError, json.JSONDecodeError) as e:
        die(f"--append: cannot parse existing raw {out_path}: {e}")
    if len(recs) != LAUNCHES:
        die(f"--append: existing raw holds {len(recs)} records, "
            f"expected exactly {LAUNCHES}")
    slots = [r.get("slot_pos") for r in recs]
    if sorted(slots) != list(range(LAUNCHES)):
        die("--append: existing raw slot_pos values are not exactly "
            f"0..{LAUNCHES - 1} (corrupt or foreign raw file)")
    shas = {r.get("bin_sha256") for r in recs}
    if len(shas) != 1 or identity[-1].split(": ", 1)[1] not in shas:
        die("--append: existing raw bin_sha256 does not match this "
            "invocation's single binary sha256")


def run(out_path, bin_path, bin_sha, requested_mode, commit, compiler,
        append):
    pos_count = check_schedule()
    host = socket.gethostname()
    cpu = "unknown"
    try:
        with open("/proc/cpuinfo", "r", encoding="utf8") as f:
            for line in f:
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    # READ-ONLY sysfs observation, immediately before the launches. The
    # driver never writes sysfs; a requested/actual mismatch is recorded as
    # metadata (mode/requested_mode/mode_mismatch), never an abort.
    sysfs_raw, actual_mode = read_thp_active()
    machine_path = os.path.join(os.path.dirname(os.path.abspath(out_path)),
                                "machine.txt")
    identity = machine_identity_lines(host, commit, compiler, cpu, bin_sha)
    if append:
        verify_append(out_path, machine_path, identity)
    # Smaps snapshots live in a `smaps` directory next to the raw output;
    # one UNIQUELY named file per captured launch (mode/scenario/arm plus
    # slot_pos and a per-invocation attempt counter; no secrets in names),
    # unlinked before the launch so only a fresh file can be read.
    out_dir = os.path.dirname(os.path.abspath(out_path))
    smaps_dir = os.path.join(out_dir, "smaps")
    os.makedirs(smaps_dir, exist_ok=True)
    base = LAUNCHES if append else 0
    capture_attempt = 0
    # Count of launches whose per-child before/after sysfs observations
    # disagree with the requested mode; the final message (established vs
    # WARNING) is based on this, not on the initial pre-launch read.
    mismatch_count = 0
    machine_lines = identity + machine_mode_lines(
        requested_mode, sysfs_raw, actual_mode,
        actual_mode != requested_mode)
    gzip_mode = "at" if append else "wt"
    with gzip.open(out_path, gzip_mode, encoding="utf8") as fo:
        n = 0
        for si, scenario in enumerate(SCENARIOS):
            for rep in range(1, REPS + 1):
                g = si * REPS + (rep - 1)
                row = williams_row(g)
                order = ",".join(ARMS[i] for i in row)
                for pos, arm_idx in enumerate(row):
                    arm = ARMS[arm_idx]
                    slot_pos = base + 4 * g + pos
                    argv = [bin_path, scenario, arm, str(SEED), str(SCALE)]
                    where = (f"p316 {requested_mode}/{actual_mode} "
                             f"{scenario} rep {rep} pos {pos} "
                             f"slot {slot_pos} {arm}")
                    # Smaps capture (enabled.rs calls the smaps hooks): only
                    # the flagged launches carry the two variables; every
                    # other child gets them explicitly UNSET so no parent
                    # environment pollution leaks in. No other WJ_* variable
                    # is ever set.
                    env = os.environ.copy()
                    capture = (scenario in SMAPS_SCENARIOS
                               and rep == SMAPS_REP)
                    for k in SMAPS_ENV:
                        env.pop(k, None)
                    smaps_path = None
                    if capture:
                        capture_attempt += 1
                        smaps_path = os.path.join(
                            smaps_dir,
                            f"{requested_mode}_{scenario}_{arm}"
                            f"_slot{slot_pos}_try{capture_attempt}.json")
                        env["G1_SMAPS_SNAPSHOT"] = "1"
                        env["G1_SMAPS_OUT"] = smaps_path
                        # Zero-trust freshness: a stale snapshot (left over
                        # from a previous run or attempt) must never be
                        # accepted. Remove any pre-existing file at the
                        # EXACT target path immediately before the launch,
                        # then require the file afterwards — it can then
                        # only have been created by THIS child launch.
                        try:
                            os.unlink(smaps_path)
                        except FileNotFoundError:
                            pass
                    # READ-ONLY sysfs observation, immediately BEFORE the
                    # child launch, then again immediately AFTER it returns
                    # (the after-read runs even if the child exits nonzero;
                    # only a spawn failure of launch() itself can skip it —
                    # in that case the driver errors out entirely). The
                    # driver never writes sysfs; mismatches are recorded as
                    # metadata and rejected by the reducer, never an abort.
                    before_raw, pre_mode = read_thp_active()
                    try:
                        exit_code, ru, out_text, err_text = launch(argv, env)
                    finally:
                        after_raw, post_mode = read_thp_active()
                    smaps_snapshot = None
                    if capture:
                        if not os.path.isfile(smaps_path):
                            die(f"{where}: expected smaps snapshot at "
                                f"{smaps_path} does not exist")
                        with open(smaps_path, "r", encoding="utf8") as sf:
                            smaps_snapshot = parse_smaps_snapshot(
                                sf.read().strip(), where)
                    rec = make_record(
                        argv=argv, bin_sha256=bin_sha,
                        requested_mode=requested_mode,
                        actual_mode=pre_mode, sysfs_raw=before_raw,
                        scenario=scenario, rep=rep, arm=arm, pos=pos,
                        slot_pos=slot_pos, order=order, exit_code=exit_code,
                        rusage={
                            "utime_s": ru.ru_utime,
                            "stime_s": ru.ru_stime,
                            "minflt": ru.ru_minflt,
                            "maxrss_kb": ru.ru_maxrss,
                        },
                        stdout=out_text,
                        stderr=(err_text[-4000:] if exit_code != 0
                                else None),
                        smaps_snapshot=smaps_snapshot)
                    # Per-record sysfs observations: `mode` is the pre-launch
                    # active token, `sysfs_raw` the before-read raw line (kept
                    # for existing parser/machine comparison); the before and
                    # after observations are carried verbatim, and
                    # mode_mismatch flags requested/pre/post disagreement.
                    rec["sysfs_before_raw"] = before_raw
                    rec["sysfs_before_mode"] = pre_mode
                    rec["sysfs_after_raw"] = after_raw
                    rec["sysfs_after_mode"] = post_mode
                    rec["mode_mismatch"] = (pre_mode != requested_mode
                                            or post_mode != requested_mode
                                            or pre_mode != post_mode)
                    validate_child(rec, where)
                    fo.write(json.dumps(rec) + "\n")
                    fo.flush()
                    n += 1
                    # Accumulate per-child before/after agreement with the
                    # requested mode; the final verdict below uses ONLY
                    # these per-launch observations, never the initial read.
                    mismatch_count += rec["mode_mismatch"]
            print(f"p316_driver: {requested_mode} {scenario} done "
                  f"({n}/{LAUNCHES} launches, slots "
                  f"{base + si * REPS * len(ARMS)}.."
                  f"{base + (si + 1) * REPS * len(ARMS) - 1})", flush=True)
    if n != LAUNCHES:
        die(f"launch count {n} != expected {LAUNCHES}")
    with open(machine_path, "a" if append else "w", encoding="utf8") as f:
        f.write("\n".join(machine_lines) + "\n")
    print(f"p316_driver: wrote {out_path} ({n} launches = "
          f"{len(SCENARIOS)} scenarios x {REPS} reps x "
          f"{len(ARMS)} arms; expect {LAUNCHES})")
    print(f"p316_driver: wrote {machine_path}")
    print(f"p316_driver: arm/position counts: "
          f"{sorted(f'{a}@{p}={c}' for (a, p), c in pos_count.items())}")
    if mismatch_count:
        print(f"p316_driver: WARNING sysfs mode mismatch in "
              f"{mismatch_count}/{LAUNCHES} launches (requested "
              f"{requested_mode}; initial read was {actual_mode}) — per "
              f"launch the records carry mode/sysfs_before_mode/"
              f"sysfs_after_mode and mode_mismatch=true (reducer will "
              f"reject those records); NOT established as requested")
    else:
        print(f"p316_driver: sysfs mode {requested_mode} established as "
              f"requested across all {n} launches")


def main():
    ap = argparse.ArgumentParser(
        description="P316 THP min-cost driver (160 g1_wild_judge launches "
                    "per invocation; run once per THP mode)")
    ap.add_argument("--mode", required=True, choices=MODES,
                    help="REQUESTED THP sysfs mode for this invocation "
                         "(the driver never writes sysfs; records carry the "
                         "actually active mode)")
    ap.add_argument("--bin", required=True,
                    help="path to the single g1_wild_judge binary")
    ap.add_argument("--out", required=True,
                    help="raw output path, gzip JSONL (…raw.jsonl.gz); "
                         "machine.txt is written next to it")
    ap.add_argument("--commit", required=True,
                    help="commit recorded in machine.txt (the driver never "
                         "calls git)")
    ap.add_argument("--compiler", required=True,
                    help="compiler identity recorded in machine.txt")
    ap.add_argument("--append", action="store_true",
                    help="append to --out and machine.txt instead of "
                         "truncating (second mode only; requires existing "
                         "out/machine, identical identity/sha256 and the "
                         "first invocation being the madvise mode cell)")
    args = ap.parse_args()
    if not os.path.isfile(args.bin):
        die(f"{args.bin}: not a file")
    if not args.out.endswith(".gz"):
        die(f"--out must be a gzip path (…jsonl.gz), got {args.out!r}")
    parent = os.path.dirname(os.path.abspath(args.out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    run(args.out, args.bin, sha256_file(args.bin), args.mode,
        args.commit, args.compiler, args.append)


if __name__ == "__main__":
    main()
