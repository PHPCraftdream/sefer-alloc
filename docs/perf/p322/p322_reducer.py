#!/usr/bin/env python3
"""P322 G1 seed-sweep reducer (task #322). Cargo-free, git-free, stdlib-only.

Reads ONLY the raw JSONL written by docs/perf/p322/p322_driver.py (raw or
.gz) and a machine.txt passport. Imports the ONE shared THP parsing rule
(docs/perf/p318/thp_mode.py — never re-implemented here) and the ONE shared
schedule + record builder (docs/perf/p322/p322_driver.py — fixtures are made
by the same make_record the driver launches with). Never invokes cargo/git.

CLI:
  p322_reducer.py <raw.jsonl[.gz]> --machine machine.txt --scenarios wild[,..]
      --report report.md --csv summary.csv --losses losses.jsonl [--check]
  p322_reducer.py --selftest

Validation (hard-reject, nothing scored otherwise):
  - strict record schema, manifest first line, status last line;
  - file order == planned launch order (scenario-major x scale x seed x rep,
    positions 0..2, order field == the deterministic per-cell permutation
    rotation recomputed from p322_driver.cell_order);
  - FULL results require exactly N = len(scenarios)*2*16*6*3 records, the
    complete planned set, one position balance of 2 per (arm, position) per
    cell, and status.incomplete == false; a partial run is accepted ONLY
    when the driver marked it incomplete, and only as WHOLE blocks (each
    present (seed x rep) triplet has all three arms) — then the report is
    explicitly INCOMPLETE with NO score and NO LOSS;
  - exactly ONE binary sha256 everywhere, argv[0] absolute with
    basename(argv[0]) == bin == g1_wild_judge;
  - every triple (scenario, scale, seed, rep): checksum AND ops identical
    across the three arms (same ordered request stream — the judge seed is
    the effective seed = seed|1);
  - the 16 seeds are odd 1..31 with DISTINCT effective seeds (alias /
    collision rejection);
  - positive integer ops and finite positive ns_per_op (zero denominator
    and non-finite ratios rejected);
  - host class AMD/Intel case-insensitive from the machine CPU model;
    machine THP active token parsed by the shared rule and REQUIRED to be
    `madvise` (never written, only read back).

Statistics (§7 of docs/research/321_standard_benchmark_coverage.md, fixed
before any data): per scenario x scale and pair (sefer/mi primary; sefer/sys
and mi/sys reported separately, NEVER pooled across hosts and never scored),
r = ns_per_op(numerator)/ns_per_op(denominator) per matched repetition;
within seed L_s = mean of the 6 paired logs, exp(L_s) with a two-sided 95%
Student-t interval (df = 5, t = 2.571); over the 16 seeds: min/median/max of
exp(L_s), worst seed, fractions exp(L_s) > 1 and > 1.03; ensemble point
exp(mean_s L_s) with a 95% seed-cluster bootstrap (10000 iterations,
random.Random(321), resample the 16 seeds with replacement, then the 6
repetitions within each selected seed with replacement, percentile 2.5/97.5).
LOSS (primary sefer/mi only) iff ensemble point > 1.03 AND bootstrap lower
> 1; a single seed is marked as a seed loss on the same rule with its own
t interval even when the ensemble is not a LOSS.

Outputs: report.md, deterministic summary.csv, losses.jsonl (one JSON
object per LOSS with a deterministic loss_id, real raw pair IDs — for an
ensemble the median-nearest AND the worst seed, each tagged `selection`
median/worst/seed and deduplicated when the two coincide — the ABSOLUTE
mean paired ns/op gap and the binary hash). --check byte-compares all
generated outputs (report, CSV AND losses) against the existing files
WITHOUT overwriting; the bootstrap is deterministic.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
import random
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "p318"))
import thp_mode  # ONE shared THP raw-line parsing rule (no local re-parse)
sys.path.insert(0, _HERE)
import p322_driver as drv  # ONE shared schedule + record builder

SCHEMA = "p322/1"
T95_DF5 = 2.571                 # two-sided 95% Student-t, df = 5
BOOTSTRAP_ITERS = 10000
BOOTSTRAP_SEED = 321
LOSS_POINT = 1.03
PAIRS = (("sefer", "mi"), ("sefer", "sys"), ("mi", "sys"))
PRIMARY_PAIR = ("sefer", "mi")
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
LINE_RE = re.compile(r"^([A-Za-z0-9 ]+): (.*)$")
# Strict record schemas: NO unconfirmed extra keys. The judge JSON itself MAY
# carry extra feature-gated fields (only the required keys are enforced
# there); the driver's wrapper records are exact.
MANIFEST_KEYS = {"schema", "family", "kind", "scenarios", "scales", "seeds",
                 "reps", "arms", "planned_n", "bin", "bin_sha256"}
STATUS_KEYS = {"schema", "family", "kind", "incomplete", "records",
               "planned_n", "completed_blocks"}
LAUNCH_KEYS = {"schema", "family", "scenario", "scale", "seed",
               "effective_seed", "rep", "pos", "arm", "order", "bin",
               "bin_sha256", "argv", "exit", "rusage", "stdout", "judge"}
RUSAGE_KEYS = {"utime_s", "stime_s", "minflt", "majflt", "maxrss_kb"}


class ReduceError(Exception):
    """Any validation failure: nothing is scored."""


# ── machine.txt passport ─────────────────────────────────────────────────────
def parse_machine(path):
    """First-wins `Key: value` passport. Requires cpu, os and the RAW
    `THP enabled:` line; the active token comes ONLY from the shared rule."""
    id_ = {}
    with open(path, "r", encoding="utf8") as f:
        return parse_machine_text(f.read(), path)


REQUIRED_MACHINE_KEYS = ("git_head", "rustc", "cpu", "os", "thp_enabled",
                         "binary_sha256")


def parse_machine_text(text, path="<machine fixture>"):
    """Strict machine passport: `Key: value` lines; a DUPLICATE key is
    accepted only when its value is IDENTICAL, otherwise hard reject.
    Requires the full identity set incl. `binary sha256` (64 hex) — the
    value is cross-checked against the manifest binary hash in load_state."""
    id_ = {}
    for line in text.splitlines():
        m = LINE_RE.match(line.rstrip("\n"))
        if not m:
            continue                      # lscpu/uname noise, ignored
        key = m.group(1).lower().replace(" ", "_")
        value = m.group(2)
        if key in id_:
            if id_[key] != value:
                raise ReduceError(f"{path}: conflicting duplicate machine "
                                  f"key `{key}`: {id_[key]!r} vs {value!r}")
            continue                      # identical duplicate accepted
        id_[key] = value
    for k in REQUIRED_MACHINE_KEYS:
        if k not in id_:
            raise ReduceError(f"{path}: missing machine line for {k}")
    if not SHA_RE.fullmatch(id_["binary_sha256"]):
        raise ReduceError(f"{path}: binary sha256 must be 64 hex, got "
                          f"{id_['binary_sha256']!r}")
    id_["thp_mode_raw"] = id_["thp_enabled"]
    try:
        id_["thp_mode"] = thp_mode.parse_thp_token(id_["thp_enabled"])
    except ValueError as e:
        raise ReduceError(f"{path}: {e}")
    if id_["thp_mode"] != "madvise":
        raise ReduceError(f"{path}: THP active token "
                          f"`{id_['thp_mode']}` is not the required "
                          f"`madvise` (raw: {id_['thp_mode_raw']!r}); THP is "
                          "read-only and the run is not scorable")
    model = id_["cpu"].upper()
    if "AMD" in model:
        id_["host_class"] = "AMD"
    elif "INTEL" in model:
        id_["host_class"] = "Intel"
    else:
        raise ReduceError(f"{path}: cpu {id_['cpu']!r} is neither AMD nor "
                          "Intel (case-insensitive) — host class undetermined")
    return id_


def parse_jsonl(path):
    opener = gzip.open if path.endswith(".gz") else open
    recs = []
    with opener(path, "rt", encoding="utf8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ReduceError(f"{path}:{i + 1}: {e}")
    return recs


# ── raw validation ───────────────────────────────────────────────────────────
def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _finite_pos(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v > 0 and math.isfinite(v))


def _checksum_key(v):
    """Judge checksum: int or decimal string; canonical decimal form."""
    if isinstance(v, bool):
        raise ReduceError(f"checksum must be an integer, got {v!r}")
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str) and re.fullmatch(r"[0-9]+", v):
        return v
    raise ReduceError(f"checksum must be an integer or decimal string, "
                      f"got {v!r}")


def validate_manifest(m, scenarios):
    if not isinstance(m, dict) or m.get("kind") != "manifest" \
            or m.get("schema") != SCHEMA or m.get("family") != "p322":
        raise ReduceError("first raw line must be the p322 manifest record")
    extra = set(m) - MANIFEST_KEYS
    missing = MANIFEST_KEYS - set(m)
    if extra or missing:
        raise ReduceError(f"manifest keys must be EXACTLY "
                          f"{sorted(MANIFEST_KEYS)}; unknown "
                          f"{sorted(extra)}, missing {sorted(missing)}")
    if m.get("scenarios") != list(scenarios):
        raise ReduceError(f"manifest scenarios {m.get('scenarios')!r} != "
                          f"requested {list(scenarios)!r}")
    if m.get("scales") != list(drv.SCALES) \
            or m.get("reps") != drv.REPS or m.get("arms") != list(drv.ARMS):
        raise ReduceError("manifest scales/reps/arms do not match the "
                          "p322 plan constants")
    want_n = drv.planned_n(scenarios)
    if m.get("planned_n") != want_n:
        raise ReduceError(f"manifest planned_n {m.get('planned_n')!r} != {want_n}")
    if m.get("bin") != drv.BIN_BASENAME:
        raise ReduceError(f"manifest bin {m.get('bin')!r} != "
                          f"{drv.BIN_BASENAME!r}")
    if not isinstance(m.get("bin_sha256"), str) \
            or not SHA_RE.fullmatch(m["bin_sha256"]):
        raise ReduceError("manifest bin_sha256 must be 64 hex")
    seeds = m.get("seeds")
    # 1) base type/length: exactly 16 integers (oddness NOT yet enforced,
    #    so an even alias reaches the collision check below)
    if not (isinstance(seeds, list) and len(seeds) == 16
            and all(isinstance(s, int) and not isinstance(s, bool)
                    for s in seeds)):
        raise ReduceError("manifest seeds must be a list of 16 integers")
    # 2) alias collisions under the judge's seed|1 (checked BEFORE the
    #    roster so a colliding pair like {4, 5} is named explicitly)
    eff = [drv.effective_seed(s) for s in seeds]
    if len(set(eff)) != 16:
        coll = sorted({s for s in seeds if eff.count(drv.effective_seed(s)) > 1})
        raise ReduceError(f"seed alias collision: seeds {coll} share an "
                          f"effective seed|1 value (judge Rng(seed | 1))")
    # 3) strict roster: exactly the 16 odd seeds 1..31
    if set(seeds) != set(drv.SEEDS):
        raise ReduceError("manifest seeds must be exactly the 16 odd seeds "
                          "1..31, got " + repr(sorted(seeds)))


def validate_status(s, launches, scenarios):
    if not isinstance(s, dict) or s.get("kind") != "status" \
            or s.get("schema") != SCHEMA:
        raise ReduceError("last raw line must be the p322 status record")
    if s.get("family") != "p322":
        raise ReduceError(f"status family must be 'p322', "
                          f"got {s.get('family')!r}")
    extra = set(s) - STATUS_KEYS
    missing = STATUS_KEYS - set(s)
    if extra or missing:
        raise ReduceError(f"status keys must be EXACTLY {sorted(STATUS_KEYS)}; "
                          f"unknown {sorted(extra)}, missing {sorted(missing)}")
    inc = s.get("incomplete")
    if not isinstance(inc, bool):
        raise ReduceError("status incomplete must be a bool")
    want_n = drv.planned_n(scenarios)
    if s.get("planned_n") != want_n:
        raise ReduceError("status planned_n mismatch")
    if s.get("records") != len(launches):
        raise ReduceError(f"status records {s.get('records')!r} != "
                          f"{len(launches)} launch records in the file")
    if inc and len(launches) == want_n:
        raise ReduceError("status says incomplete but the file carries all "
                          "N planned records")
    if not inc and len(launches) != want_n:
        raise ReduceError(f"complete status but {len(launches)} records != "
                          f"N = {want_n} (missing record(s))")
    if len(launches) % 3 != 0 or s.get("completed_blocks") != len(launches) // 3:
        raise ReduceError("records must be whole (seed x rep) triplets of 3")
    return inc


def validate_launch(rec, where, manifest, block, pos):
    """One launch record; block = (scenario, scale, seed, rep)."""
    sc, scale, seed, rep = block
    if not isinstance(rec, dict) or rec.get("schema") != SCHEMA \
            or rec.get("family") != "p322":
        raise ReduceError(f"{where}: not a p322/1 launch record")
    extra = set(rec) - LAUNCH_KEYS - {"stderr_tail"}
    missing = LAUNCH_KEYS - set(rec)
    if extra or missing:
        raise ReduceError(f"{where}: launch keys must be EXACTLY "
                          f"{sorted(LAUNCH_KEYS)} (+ stderr_tail ONLY for a "
                          f"failed launch); unknown {sorted(extra)}, missing "
                          f"{sorted(missing)}")
    if "stderr_tail" in rec and rec.get("exit") == 0:
        raise ReduceError(f"{where}: stderr_tail is only allowed on a FAILED "
                          "launch (exit != 0)")
    for k, want in (("scenario", sc), ("scale", scale), ("seed", seed),
                    ("rep", rep), ("pos", pos)):
        got = rec.get(k)
        if k == "scale":
            if not (isinstance(got, (int, float))
                    and not isinstance(got, bool)
                    and abs(got - want) < 1e-9):
                raise ReduceError(f"{where}: scale {got!r} != {want}")
        elif got != want:
            raise ReduceError(f"{where}: {k} {got!r} != planned {want!r}")
    arm, order = rec.get("arm"), rec.get("order")
    want_order = drv.cell_order(sc, scale, seed, rep)
    if order != ",".join(want_order):
        raise ReduceError(f"{where}: declared order {order!r} != the "
                          f"deterministic rotation {','.join(want_order)!r} "
                          "(imbalance/order rejection)")
    if arm != want_order[pos]:
        raise ReduceError(f"{where}: arm {arm!r} != order[{pos}] "
                          f"{want_order[pos]!r}")
    if rec.get("effective_seed") != drv.effective_seed(seed):
        raise ReduceError(f"{where}: effective_seed "
                          f"{rec.get('effective_seed')!r} != "
                          f"{drv.effective_seed(seed)} (judge seed|1)")
    if rec.get("bin") != manifest["bin"]:
        raise ReduceError(f"{where}: bin basename {rec.get('bin')!r}")
    if rec.get("bin_sha256") != manifest["bin_sha256"]:
        raise ReduceError(f"{where}: binary sha256 must be the ONE manifest "
                          f"hash {manifest['bin_sha256']}")
    argv = rec.get("argv")
    if not (isinstance(argv, list) and argv
            and all(isinstance(a, str) for a in argv)):
        raise ReduceError(f"{where}: argv must be a list of strings")
    if not os.path.isabs(argv[0]):
        raise ReduceError(f"{where}: argv[0] must be ABSOLUTE, got {argv[0]!r}")
    if os.path.basename(argv[0]) != manifest["bin"]:
        raise ReduceError(f"{where}: basename(argv[0]) "
                          f"{os.path.basename(argv[0])!r} != bin "
                          f"{manifest['bin']!r}")
    if argv[1:] != [sc, arm, str(seed), repr(scale)]:
        raise ReduceError(f"{where}: argv {argv!r} must be "
                          f"[bin, {sc!r}, {arm!r}, {seed!r}, {scale!r}]")
    if rec.get("exit") != 0:
        raise ReduceError(f"{where}: nonzero child exit "
                          f"{rec.get('exit')!r} (judge failure)")
    ru = rec.get("rusage")
    if not isinstance(ru, dict):
        raise ReduceError(f"{where}: no wait4 rusage")
    if set(ru) != RUSAGE_KEYS:
        raise ReduceError(f"{where}: rusage keys must be exactly "
                          f"{sorted(RUSAGE_KEYS)}, got {sorted(ru)}")
    if ru.get("utime_s", -1) < 0 or ru.get("stime_s", -1) < 0 \
            or ru["utime_s"] + ru["stime_s"] <= 0:
        raise ReduceError(f"{where}: wait4 CPU must be positive")
    for k in ("minflt", "majflt", "maxrss_kb"):
        if not _nonneg_int(ru.get(k)):
            raise ReduceError(f"{where}: rusage {k} must be a non-negative int")
    if ru["maxrss_kb"] <= 0:
        raise ReduceError(f"{where}: maxrss_kb must be positive")
    out = rec.get("stdout")
    if not isinstance(out, str) or not out.strip():
        raise ReduceError(f"{where}: stdout must be a non-empty string")
    lines = [l for l in out.split("\n") if l.strip()]
    if not lines:
        raise ReduceError(f"{where}: empty stdout")
    try:
        parsed = json.loads(lines[-1])
    except json.JSONDecodeError as e:
        raise ReduceError(f"{where}: last stdout line is not JSON: {e}")
    if parsed != rec.get("judge"):
        raise ReduceError(f"{where}: parsed stdout JSON != nested judge record")
    j = rec.get("judge")
    if not isinstance(j, dict):
        raise ReduceError(f"{where}: judge record must be a JSON object")
    for k in drv.JUDGE_KEYS:
        if k not in j:
            raise ReduceError(f"{where}: judge JSON missing key {k!r} "
                              f"(required: {drv.JUDGE_KEYS})")
    if j["scenario"] != sc or j["arm"] != arm:
        raise ReduceError(f"{where}: judge scenario/arm echo mismatch")
    if j["seed"] != seed:
        raise ReduceError(f"{where}: judge seed echo {j['seed']!r} != {seed}")
    if not (isinstance(j["scale"], (int, float))
            and not isinstance(j["scale"], bool)
            and abs(j["scale"] - scale) < 1e-9):
        raise ReduceError(f"{where}: judge scale echo {j['scale']!r} != {scale}")
    if not _nonneg_int(j["ops"]) or j["ops"] == 0:
        raise ReduceError(f"{where}: ops {j['ops']!r} must be a positive "
                          "integer (zero denominator rejected)")
    if not _finite_pos(j["ns_per_op"]):
        raise ReduceError(f"{where}: ns_per_op {j['ns_per_op']!r} must be "
                          "finite and positive (zero denominator / "
                          "non-finite ratio rejected)")
    for k in ("peak_rss", "end_rss"):
        if not _nonneg_int(j[k]):
            raise ReduceError(f"{where}: judge {k} must be a non-negative int")
    _checksum_key(j["checksum"])
    return j


def load_state(raw_path, machine_path, scenarios):
    """Validate everything; returns (id_, state) where state carries
    accepted triple data and completeness."""
    id_ = parse_machine(machine_path)
    recs = parse_jsonl(raw_path)
    if len(recs) < 3:
        raise ReduceError("raw file needs manifest + >=1 block(3) + status")
    manifest, status, launches = recs[0], recs[-1], recs[1:-1]
    validate_manifest(manifest, scenarios)
    if id_["binary_sha256"] != manifest["bin_sha256"]:
        raise ReduceError(f"machine binary sha256 {id_['binary_sha256']} != "
                          f"manifest bin_sha256 {manifest['bin_sha256']} "
                          "— one binary per run")
    incomplete = validate_status(status, launches, scenarios)

    blocks = []
    for sc in manifest["scenarios"]:
        for scale in drv.SCALES:
            for seed in manifest["seeds"]:
                for rep in range(1, drv.REPS + 1):
                    blocks.append((sc, scale, seed, rep))
    data = {}
    seen_keys = set()
    for i, rec in enumerate(launches):
        blk = i // 3
        pos = i % 3
        if blk >= len(blocks):
            raise ReduceError("more launch records than the plan allows")
        sc, scale, seed, rep = blocks[blk]
        where = f"rec {i} block {blk} pos {pos}"
        if not isinstance(rec, dict):
            raise ReduceError(f"{where}: not a JSON object")
        key = (rec.get("scenario"), rec.get("scale"), rec.get("seed"),
               rec.get("rep"), rec.get("arm"))
        if key[0] != sc or key[2] != seed or key[3] != rep:
            raise ReduceError(f"{where}: record {key!r} out of the planned "
                              "launch order")
        if key in seen_keys:
            raise ReduceError(f"{where}: duplicate launch {key}")
        seen_keys.add(key)
        j = validate_launch(rec, where, manifest, blocks[blk], pos)
        arm = rec["arm"]
        eff = drv.effective_seed(seed)
        data.setdefault((sc, scale), {}).setdefault((seed, rep), {})[arm] = j

    for (sc, scale), cells in data.items():
        for (seed, rep), arms in cells.items():
            if len(arms) != 3:
                raise ReduceError(f"{sc} scale {scale} seed {seed} rep {rep}: "
                                  f"incomplete triplet ({sorted(arms)})")
            cks = {_checksum_key(a["checksum"]) for a in arms.values()}
            if len(cks) != 1:
                raise ReduceError(f"{sc} scale {scale} seed {seed} rep {rep}: "
                                  "checksums differ across arms "
                                  f"({sorted(cks)}) — same-stream oracle")
            ops = {a["ops"] for a in arms.values()}
            if len(ops) != 1:
                raise ReduceError(f"{sc} scale {scale} seed {seed} rep {rep}: "
                                  f"ops differ across arms ({sorted(ops)})")

    # Same-stream oracle ACROSS REPETITIONS: the judge is deterministic for a
    # given (effective seed, scale), so ALL six reps of one
    # (scenario, scale, seed) cell share ONE checksum and ONE op count; a
    # differing rep is corruption, not noise.
    for (sc, scale), cells in data.items():
        for seed in sorted({s for (s, _r) in cells}):
            rep_arms = [arms for (s, _r), arms in cells.items() if s == seed]
            cks = {_checksum_key(a["checksum"])
                   for arms in rep_arms for a in arms.values()}
            if len(cks) != 1:
                raise ReduceError(f"{sc} scale {scale} seed {seed}: checksums "
                                  f"differ ACROSS repetitions ({sorted(cks)}) "
                                  "— deterministic-judge oracle violated")
            ops = {a["ops"] for arms in rep_arms for a in arms.values()}
            if len(ops) != 1:
                raise ReduceError(f"{sc} scale {scale} seed {seed}: ops differ "
                                  f"ACROSS repetitions ({sorted(ops)})")

    if not incomplete:
        want_seeds = set(manifest["seeds"])
        got_seeds = {s for (_, _, s, _) in blocks}
        if got_seeds != want_seeds:
            raise ReduceError("full run must cover exactly the 16 odd seeds "
                              f"1..31, got {sorted(got_seeds)}")
        # position balance: each arm exactly twice in each position per cell
        validate_position_balance(position_counts(blocks, launches))
    return id_, {
        "manifest": manifest, "status": status, "incomplete": incomplete,
        "n_records": len(launches),
        "n_blocks": len(launches) // 3,
        "planned_n": drv.planned_n(scenarios),
        "planned_blocks": len(blocks),
        "scenarios": scenarios,
        "data": data,
    }


# ── statistics (§7 rule, fixed before data) ──────────────────────────────────
def position_counts(blocks, launches):
    """{(scenario, scale, seed): {(arm, pos): count}} over the launches."""
    counts = {}
    for i, rec in enumerate(launches):
        blk = i // 3
        sc, scale, seed, rep = blocks[blk]
        counts.setdefault((sc, scale, seed), {}) \
              .setdefault((rec["arm"], i % 3), 0)
        counts[(sc, scale, seed)][(rec["arm"], i % 3)] += 1
    return counts


def validate_position_balance(counts):
    """Each arm EXACTLY twice in each launch position, per
    (scenario, scale, seed) cell. Raised as an explicit imbalance."""
    for cell, cc in counts.items():
        for arm in drv.ARMS:
            for pos in range(3):
                if cc.get((arm, pos), 0) != 2:
                    raise ReduceError(f"{cell}: arm {arm} position {pos} "
                                      f"count {cc.get((arm, pos), 0)} != "
                                      "2 (balanced rotation required)")


def paired_ratio(data, sc, scale, seed, rep, pair):
    """ns_per_op(num) / ns_per_op(den) for one matched repetition. Both
    operands are ALREADY validated finite positive, but the QUOTIENT can
    still overflow to inf (or underflow to 0) from finite operands — that
    is rejected here with the full cell identity, never silently scored."""
    num, den = pair
    arms = data[(sc, scale)][(seed, rep)]
    ratio = arms[num]["ns_per_op"] / arms[den]["ns_per_op"]
    if not (math.isfinite(ratio) and ratio > 0):
        raise ReduceError(
            f"{sc} scale {scale} seed {seed} rep {rep} pair {num}/{den}: "
            f"ratio {ratio!r} of finite positive ns_per_op values "
            f"({arms[num]['ns_per_op']} / {arms[den]['ns_per_op']}) is not "
            "finite positive — non-finite ratio rejected")
    return ratio


def pair_logs(data, sc, scale, pair):
    """{seed: [6 paired log ratios in rep order]} or None if absent."""
    num, den = pair
    cells = data.get((sc, scale))
    if not cells:
        return None
    out = {}
    for (seed, rep), arms in cells.items():
        if num in arms and den in arms:
            out.setdefault(seed, []).append(
                (rep, math.log(paired_ratio(data, sc, scale, seed, rep,
                                            pair))))
    for s in out:
        out[s] = [v for _, v in sorted(out[s])]
    seeds = {s for s in out if len(out[s]) == drv.REPS}
    if not seeds:
        return None
    return {s: out[s] for s in sorted(seeds)}


def t_ci(logs):
    m = sum(logs) / len(logs)
    sd = math.sqrt(sum((v - m) ** 2 for v in logs) / (len(logs) - 1))
    half = T95_DF5 * sd / math.sqrt(len(logs))
    return math.exp(m - half), math.exp(m + half)


def bootstrap_ci(logs_by_seed):
    rng = random.Random(BOOTSTRAP_SEED)
    seeds = sorted(logs_by_seed)
    lens = {s: len(logs_by_seed[s]) for s in seeds}
    vals = []
    for _ in range(BOOTSTRAP_ITERS):
        acc = 0.0
        for _ in range(len(seeds)):
            s = seeds[rng.randrange(len(seeds))]
            logs = logs_by_seed[s]
            acc += sum(logs[rng.randrange(lens[s])]
                       for _ in range(lens[s])) / lens[s]
        vals.append(acc / len(seeds))
    vals.sort()
    lo = math.exp(vals[int(0.025 * BOOTSTRAP_ITERS)])
    hi = math.exp(vals[min(int(0.975 * BOOTSTRAP_ITERS),
                           BOOTSTRAP_ITERS - 1)])
    return lo, hi


def analyze_pair(logs_by_seed):
    """Full §7 statistics for one pair; logs_by_seed: {seed: [6 logs]}."""
    seed_gm = {s: math.exp(sum(v) / len(v)) for s, v in logs_by_seed.items()}
    seed_ci = {s: t_ci(v) for s, v in logs_by_seed.items()}
    vals = sorted(seed_gm.values())
    point = math.exp(sum(math.log(g) for g in seed_gm.values())
                     / len(seed_gm))
    boot_lo, boot_hi = bootstrap_ci(logs_by_seed)
    worst = max(seed_gm, key=lambda s: seed_gm[s])
    mid = (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2 \
        if len(vals) % 2 == 0 else vals[len(vals) // 2]
    # §8 #321: the "median seed" is the seed whose ratio is NEAREST TO THE
    # MEDIAN of the 16 seed ratios (mid) — NOT nearest to the ensemble point.
    # two seeds can be exactly equidistant from the median of 16; the distance is rounded and the lower seed wins, so
    # the choice does not depend on the last bit of math.exp of the platform
    median_seed = min(seed_gm, key=lambda s: (round(abs(seed_gm[s] - mid), 9), s))
    return {
        "n_seeds": len(seed_gm), "seed_gm": seed_gm, "seed_ci": seed_ci,
        "point": point, "boot_lo": boot_lo, "boot_hi": boot_hi,
        "min": vals[0], "median": mid, "max": vals[-1], "worst_seed": worst,
        "median_seed": median_seed,
        "frac_gt1": sum(1 for v in vals if v > 1.0) / len(vals),
        "frac_gt1p03": sum(1 for v in vals if v > LOSS_POINT) / len(vals),
        "loss": point > LOSS_POINT and boot_lo > 1.0,
    }


def seed_loss(a, seed):
    """Same oriented rule per seed, with its own df=5 t interval."""
    gm = a["seed_gm"][seed]
    lo, _ = a["seed_ci"][seed]
    return gm > LOSS_POINT and lo > 1.0


def abs_gap_ns(data, sc, scale, pair, seed):
    """ABSOLUTE mean paired gap in ns/op over the seed's matched reps:
    abs(mean(num_ns - den_ns)). A LOSS has point ratio > 1.03 so the raw
    mean is positive for a real loss; abs() keeps the published quantity
    non-negative by construction and the unit explicit (ns per operation,
    paired by repetition — never normalized, never signed)."""
    num, den = pair
    cells = data[(sc, scale)]
    ds = [arms[num]["ns_per_op"] - arms[den]["ns_per_op"]
          for (s, rep), arms in cells.items() if s == seed]
    return abs(sum(ds) / len(ds))


def raw_pair_ids(state, raw_index, sc, scale, pair, seed, selection):
    """Real raw pair IDs (file index, arm, rep, scale) for ONE seed, wrapped
    with its selection tag (median / worst / seed)."""
    num, den = pair
    cells = state["data"][(sc, scale)]
    pairs = []
    for (s, rep) in sorted(k for k in cells if k[0] == seed):
        for arm in (num, den):
            pairs.append({"raw_index": raw_index[(sc, scale, s, rep, arm)],
                          "scenario": sc, "scale": scale, "seed": seed,
                          "rep": rep, "arm": arm})
    return {"seed": seed, "selection": selection, "pairs": pairs}


def ensemble_raw_selections(state, raw_index, sc, scale, pair, a):
    """§8 #321: an ensemble LOSS carries the pair IDs of BOTH the
    median-nearest and the worst seed (deduplicated to one entry when the
    two coincide)."""
    if a["median_seed"] == a["worst_seed"]:
        return [raw_pair_ids(state, raw_index, sc, scale, pair,
                             a["worst_seed"], "median==worst")]
    return [raw_pair_ids(state, raw_index, sc, scale, pair,
                         a["median_seed"], "median"),
            raw_pair_ids(state, raw_index, sc, scale, pair,
                         a["worst_seed"], "worst")]


# ── outputs ──────────────────────────────────────────────────────────────────
def fmt(v, nd=3):
    return "—" if v is None else format(v, f".{nd}f")


def collect_analyses(state):
    out = {}
    for sc in state["scenarios"]:
        for scale in drv.SCALES:
            for pair in PAIRS:
                logs = pair_logs(state["data"], sc, scale, pair)
                if logs is not None:
                    out[(sc, scale, pair)] = analyze_pair(logs)
    return out


def build_losses(state, analyses, raw_index):
    losses = []
    for (sc, scale, pair), a in sorted(analyses.items()):
        if pair != PRIMARY_PAIR:
            continue
        entries = []
        if a["loss"]:
            entries.append(("ensemble", None, a["point"],
                            (a["boot_lo"], a["boot_hi"]),
                            "seed-cluster bootstrap 95% (10000, "
                            "random.Random(321))"))
        for seed in sorted(a["seed_gm"]):
            if seed_loss(a, seed):
                lo, hi = a["seed_ci"][seed]
                entries.append(("seed", seed, a["seed_gm"][seed], (lo, hi),
                                "Student-t 95%, df=5"))
        for kind, seed, point, (lo, hi), ci_kind in entries:
            lid = hashlib_sha(f"p322|{state['id_host_class']}|{sc}|{scale}|"
                              f"{pair[0]}/{pair[1]}|{kind}|{seed}")
            losses.append({
                "schema": "p322/loss/1",
                "loss_id": f"p322-{lid}",
                "kind": kind,
                "seed": seed,
                "host_class": state["id_host_class"],
                "scenario": sc,
                "scale": scale,
                "pair": f"{pair[0]}/{pair[1]}",
                "rule": f"point > {LOSS_POINT} AND lower 95% bound > 1",
                "point_ratio": round(point, 6),
                "ci95": [round(lo, 6), round(hi, 6)],
                "ci_kind": ci_kind,
                "abs_gap_ns_per_op": {
                    "definition": "abs(mean paired (num - den) ns_per_op) "
                                  "over the seed's 6 matched repetitions",
                    "median_seed": round(
                        abs_gap_ns(state["data"], sc, scale, pair,
                                   a["median_seed"]), 3),
                    "worst_seed": round(
                        abs_gap_ns(state["data"], sc, scale, pair,
                                   a["worst_seed"]), 3),
                },
                "median_seed": a["median_seed"],
                "worst_seed": a["worst_seed"],
                "raw_pairs": (
                    ensemble_raw_selections(state, raw_index, sc, scale,
                                            pair, a)
                    if kind == "ensemble"
                    else [raw_pair_ids(state, raw_index, sc, scale, pair,
                                       seed, "seed")]),
                "bin_sha256": state["manifest"]["bin_sha256"],
            })
    return losses


def hashlib_sha(s):
    return hashlib.sha256(s.encode("utf8")).hexdigest()[:32]


def incomplete_report(state, id_):
    m = state["manifest"]
    return "\n".join([
        "# P322 — G1 seed sweep: INCOMPLETE (no score, no LOSS)", "",
        f"Raw records: {state['n_records']} of planned N = {state['planned_n']} "
        f"({state['n_blocks']} of {state['planned_blocks']} blocks). The "
        "driver stopped between whole (seed x rep) triplets under --max-minutes; "
        "per §7 #321 leftover half-blocks are never pooled and no fast-seed "
        "selection was made.",
        "", f"Host class: {id_['host_class']} (cpu `{id_['cpu']}`), OS "
        f"`{id_['os']}`, THP enabled raw `{id_['thp_mode_raw']}` (active "
        f"`{id_['thp_mode']}` by the shared rule docs/perf/p318/thp_mode.py).",
        f"Binary: {m['bin']} sha256 `{m['bin_sha256']}`.",
        "", "NO ratios, NO score and NO LOSS are derived from a partial run. "
        "Re-dispatch the same scenarios on the same host class at the same HEAD "
        "to complete the 16-seed matrix; only full runs (exactly N records, "
        "complete planned set, balanced positions) are scored.",
    ]) + "\n"


def build_report(state, id_, analyses, losses):
    if state["incomplete"]:
        return incomplete_report(state, id_)
    m = state["manifest"]
    lines = [
        "# P322 — G1 seed sweep over 16 odd seeds (g1_wild_judge, sefer/mi/sys)",
        "",
        "Derived only from the p322 raw JSONL and machine.txt; one child "
        "process per arm, strictly sequential, six permutation-rotated "
        "repetitions per (scenario, scale, seed) cell.",
        "",
        f"Host class: {id_['host_class']} (cpu `{id_['cpu']}`), OS "
        f"`{id_['os']}`, THP enabled raw `{id_['thp_mode_raw']}` (active "
        f"`{id_['thp_mode']}`, required `madvise`, shared rule "
        "docs/perf/p318/thp_mode.py).",
        f"Binary: {m['bin']} sha256 `{m['bin_sha256']}` (ONE hash for all "
        f"{state['n_records']} launches).",
        f"Plan: N = {state['planned_n']} = {len(state['scenarios'])} scenario(s) "
        f"x 2 scales x 16 odd seeds x 6 reps x 3 arms; every arm twice in "
        "every launch position per cell.",
        "",
        "Rule (§7 docs/research/321_standard_benchmark_coverage.md, fixed "
        "before data): r = ns_per_op(numerator)/ns_per_op(denominator) per "
        "matched repetition; per seed L_s = mean of the 6 paired logs, "
        "exp(L_s) with a 95% Student-t interval (df=5, t=2.571); over the 16 "
        "seeds min/median/max, worst seed, fractions >1 and >1.03; ensemble "
        "exp(mean L_s) with a seed-cluster bootstrap (10000 iterations, "
        "random.Random(321), percentile 2.5/97.5). LOSS iff point > 1.03 AND "
        "lower bound > 1. AMD and Intel are never pooled; System relations "
        "are reported separately and never scored.",
        "",
        "## Primary pair: sefer / mi",
        "",
        "| scenario | scale | ensemble [boot 95%] | seed min | median | max "
        "| worst seed | frac>1 | frac>1.03 | LOSS |",
        "|---|---|---|---:|---:|---:|---|---:|---:|---|",
    ]
    for sc in state["scenarios"]:
        for scale in drv.SCALES:
            a = analyses.get((sc, scale, PRIMARY_PAIR))
            if a is None:
                lines.append(f"| {sc} | {scale} | — | — | — | — | — | — | — "
                             "| — |")
                continue
            lines.append(
                f"| {sc} | {scale} | {fmt(a['point'])} "
                f"[{fmt(a['boot_lo'])}; {fmt(a['boot_hi'])}] | "
                f"{fmt(a['min'])} | {fmt(a['median'])} | {fmt(a['max'])} | "
                f"{a['worst_seed']} | {a['frac_gt1']:.2f} | "
                f"{a['frac_gt1p03']:.2f} | {'LOSS' if a['loss'] else 'no'} |")
    lines += ["", "## Seed losses (primary pair, same rule per seed)", ""]
    any_seed = False
    for (sc, scale, pair), a in sorted(analyses.items()):
        if pair != PRIMARY_PAIR:
            continue
        for seed in sorted(a["seed_gm"]):
            if seed_loss(a, seed):
                lo, hi = a["seed_ci"][seed]
                any_seed = True
                lines.append(f"- `{sc}` scale {scale} seed {seed}: "
                             f"exp(L_s) = {fmt(a['seed_gm'][seed])} "
                             f"[{fmt(lo)}; {fmt(hi)}] "
                             f"(t CI df=5) — marked seed loss")
    if not any_seed:
        lines.append("- none")
    lines += ["", "## System relations (reported separately, never scored, "
                  "never averaged across hosts)", "",
              "| scenario | scale | pair | ensemble [boot 95%] | seed min "
              "| median | max | worst seed | frac>1 | frac>1.03 |",
              "|---|---|---|---|---:|---:|---:|---|---:|---:|"]
    for sc in state["scenarios"]:
        for scale in drv.SCALES:
            for pair in PAIRS:
                if pair == PRIMARY_PAIR:
                    continue
                a = analyses.get((sc, scale, pair))
                if a is None:
                    continue
                lines.append(
                    f"| {sc} | {scale} | {pair[0]}/{pair[1]} | "
                    f"{fmt(a['point'])} [{fmt(a['boot_lo'])}; "
                    f"{fmt(a['boot_hi'])}] | {fmt(a['min'])} | "
                    f"{fmt(a['median'])} | {fmt(a['max'])} | "
                    f"{a['worst_seed']} | {a['frac_gt1']:.2f} | "
                    f"{a['frac_gt1p03']:.2f} |")
    lines += ["", "## Losses (losses.jsonl)", ""]
    if losses:
        for l in losses:
            lines.append(f"- `{l['loss_id']}` {l['kind']}"
                         + (f" seed {l['seed']}" if l["kind"] == "seed" else "")
                         + f" `{l['scenario']}` scale {l['scale']} "
                         f"{l['pair']}: point {l['point_ratio']} CI "
                         f"{l['ci95']} ({l['ci_kind']})")
    else:
        lines.append("- none")
    lines += ["", "Every LOSS carries raw pair IDs and the binary hash in "
                  "losses.jsonl; hand each to the #320 profiling packet per "
                  "§8 of docs/research/321_standard_benchmark_coverage.md."]
    return "\n".join(lines) + "\n"


CSV_HEADER = ("scenario", "scale", "pair", "n_seeds", "ensemble_gm",
              "boot_lo", "boot_hi", "seed_min", "seed_median", "seed_max",
              "worst_seed", "median_seed", "frac_seed_gt1",
              "frac_seed_gt1p03", "loss")


def build_csv(state, analyses):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    if state["incomplete"]:
        w.writerow(("status", "records", "planned_n", "blocks", "planned_blocks"))
        w.writerow(("INCOMPLETE-no-score-no-loss", state["n_records"],
                    state["planned_n"], state["n_blocks"],
                    state["planned_blocks"]))
        return buf.getvalue()
    w.writerow(CSV_HEADER)
    for sc in state["scenarios"]:
        for scale in drv.SCALES:
            for pair in PAIRS:
                a = analyses.get((sc, scale, pair))
                if a is None:
                    continue
                w.writerow([sc, scale, f"{pair[0]}/{pair[1]}", a["n_seeds"],
                            format(a["point"], ".6f"),
                            format(a["boot_lo"], ".6f"),
                            format(a["boot_hi"], ".6f"),
                            format(a["min"], ".6f"),
                            format(a["median"], ".6f"),
                            format(a["max"], ".6f"),
                            a["worst_seed"], a["median_seed"],
                            format(a["frac_gt1"], ".4f"),
                            format(a["frac_gt1p03"], ".4f"),
                            ("LOSS" if a["loss"] else "no")
                            if pair == PRIMARY_PAIR else ""])
    return buf.getvalue()


def build_losses_text(losses):
    return "".join(json.dumps(l) + "\n" for l in losses)


# ── pipeline ─────────────────────────────────────────────────────────────────
def reduce_all(raw_path, machine_path, scenarios):
    id_, state = load_state(raw_path, machine_path, scenarios)
    state["id_host_class"] = id_["host_class"]
    raw_index = {}
    recs = parse_jsonl(raw_path)[1:-1]
    for i, rec in enumerate(recs):
        raw_index[(rec["scenario"], rec["scale"], rec["seed"], rec["rep"],
                   rec["arm"])] = i
    analyses = collect_analyses(state)
    losses = [] if state["incomplete"] \
        else build_losses(state, analyses, raw_index)
    return id_, state, analyses, losses


def check(raw_path, machine_path, scenarios, report_path, csv_path,
          losses_path):
    try:
        id_, state, analyses, losses = reduce_all(raw_path, machine_path,
                                                  scenarios)
        want = {
            report_path: build_report(state, id_, analyses, losses),
            csv_path: build_csv(state, analyses),
            losses_path: build_losses_text(losses),
        }
        for path, body in want.items():
            with open(path, "r", encoding="utf8", newline="") as f:
                if f.read() != body:
                    return False
        return True
    except (ReduceError, OSError):
        return False


# ── --selftest ───────────────────────────────────────────────────────────────
BIN_SHA = "b" * 64
ABS_BIN = "/abs/target/release/examples/" + drv.BIN_BASENAME
MACHINE_FIXTURE = """git HEAD: 0123456789abcdef0123456789abcdef01234567
rustc: rustc 1.100.1
cpu: INTEL(R) XEON(R) PLATINUM 8370C (4 logical cores)
os: Linux-6.6-x86_64-azure
nproc: 4
THP enabled: always [madvise] never
THP defrag: always madvise [defer+madvise]
binary sha256: """ + BIN_SHA + """
"""


def fx_stdout(sc, arm, seed, scale, ops, ns, checksum):
    # the FULL real production record (unconditional suffix + #316-style
    # extras), by the driver's own fixture builder
    return drv.judge_stdout(sc, arm, seed, scale, ops, ns, checksum)


def fixture(seeds=drv.SEEDS, ratio=None, ns_override=None,
            scenarios=("wild",)):
    """Full positive fixture built with drv.make_record (the driver's own
    builder). ratio: {seed: per-rep log ratios list} for sefer/mi."""
    seeds = list(seeds)
    scenarios = tuple(scenarios)
    want_n = len(scenarios) * len(drv.SCALES) * len(seeds) * drv.REPS * 3
    recs = [{"schema": SCHEMA, "family": "p322", "kind": "manifest",
             "scenarios": list(scenarios), "scales": list(drv.SCALES),
             "seeds": seeds, "reps": drv.REPS, "arms": list(drv.ARMS),
             "planned_n": want_n,
             "bin": drv.BIN_BASENAME, "bin_sha256": BIN_SHA}]
    for (sc, scale, seed, rep) in drv.planned_blocks_scenarios(
            scenarios, seeds):
        order = drv.cell_order(sc, scale, seed, rep)
        cks = 18000000000000000000 + seed * 7   # deterministic per cell:
        ops = 1000000                           # same for ALL reps and arms
        for pos, arm in enumerate(order):
            ns = 100.0
            if ns_override is not None:
                ns = ns_override(sc, scale, seed, rep, arm)
            elif ratio is not None and seed in ratio:
                lr = ratio[seed][(rep - 1) % len(ratio[seed])]
                ns = 100.0 * (math.exp(lr) if arm == "sefer" else 1.0)
            stdout = fx_stdout(sc, arm, seed, scale, ops, ns, cks)
            recs.append(drv.selftest_record(
                scenario=sc, scale=scale, seed=seed, rep=rep, pos=pos,
                arm=arm, stdout=stdout + "\n", bin_sha256=BIN_SHA))
    n = len(recs) - 1
    recs.append({"schema": SCHEMA, "family": "p322", "kind": "status",
                 "incomplete": False, "records": n,
                 "planned_n": want_n,
                 "completed_blocks": n // 3})
    return recs


def write_and_reduce(recs, machine_text=MACHINE_FIXTURE,
                     scenarios=("wild",)):
    import tempfile
    d = tempfile.mkdtemp(prefix="p322_selftest_")
    raw = os.path.join(d, "raw.jsonl")
    mach = os.path.join(d, "machine.txt")
    with open(raw, "w", encoding="utf8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in recs))
    with open(mach, "w", encoding="utf8") as f:
        f.write(machine_text)
    id_, state, analyses, losses = reduce_all(raw, mach, tuple(scenarios))
    return {
        "report": build_report(state, id_, analyses, losses),
        "csv": build_csv(state, analyses),
        "losses": build_losses_text(losses),
        "loss_list": losses,
        "analyses": analyses,
        "state": state,
    }


def expect_reject(name, recs, machine_text=MACHINE_FIXTURE,
                  scenarios=("wild",), reason_contains=None):
    try:
        write_and_reduce(recs, machine_text, scenarios)
    except ReduceError as e:
        msg = str(e)
        if reason_contains is not None and reason_contains not in msg:
            raise SystemExit(
                f"p322_reducer selftest: {name} was rejected, but the reason "
                f"does not contain {reason_contains!r}: {msg[:160]}")
        print(f"p322_reducer selftest ok: {name} rejected ({msg[:110]})")
        return msg
    raise SystemExit(f"p322_reducer selftest: {name} was NOT rejected")


def set_judge(recs, i, **kv):
    """Mutate the nested judge record AND its stdout copy coherently."""
    rec = recs[i]
    rec["judge"] = dict(rec["judge"], **kv)
    rec["stdout"] = json.dumps(rec["judge"]) + "\n"
    return recs


def selftest():
    print("p322_reducer selftest: shared THP rule")
    thp_mode.selftest()
    print("p322_reducer selftest: machine passport")
    for cpu_line, cls in (("INTEL(R) XEON(R) PLATINUM 8370C (4 logical cores)",
                           "Intel"),
                          ("Intel(R) Xeon(R) 6975P-C (8 logical cores)",
                           "Intel"),
                          ("AMD EPYC 9V74 80-Core Processor (16 logical cores)",
                           "AMD")):
        id_ = parse_machine_text(MACHINE_FIXTURE.replace(
            "cpu: INTEL(R) XEON(R) PLATINUM 8370C (4 logical cores)",
            f"cpu: {cpu_line}"))
        assert id_["host_class"] == cls, (cpu_line, id_["host_class"])
    print("p322_reducer selftest ok: real Intel/AMD CPU formats classified "
          "case-insensitively (8370C, 6975P-C, EPYC 9V74)")
    id_ = parse_machine_text(MACHINE_FIXTURE + f"binary sha256: {BIN_SHA}\n")
    assert id_["binary_sha256"] == BIN_SHA, "identical duplicate must pass"
    print("p322_reducer selftest ok: identical duplicate `Key: value` "
          "accepted")
    for name, text in ((
            "conflicting duplicate cpu",
            MACHINE_FIXTURE + "cpu: AMD EPYC 9V74 80-Core Processor (16 "
                              "logical cores)\n"), (
            "conflicting duplicate binary sha256",
            MACHINE_FIXTURE + "binary sha256: " + "c" * 64 + "\n"), (
            "foreign THP token",
            MACHINE_FIXTURE.replace("always [madvise] never",
                                    "always [never] madvise")), (
            "missing binary sha256",
            "\n".join(l for l in MACHINE_FIXTURE.splitlines()
                      if not l.startswith("binary sha256")) + "\n")):
        try:
            parse_machine_text(text)
        except ReduceError as e:
            assert ("conflicting duplicate" in str(e)
                    or "madvise" in str(e)
                    or "missing machine line for binary_sha256" in str(e)), \
                str(e)[:100]
            print(f"p322_reducer selftest ok: machine passport {name} "
                  f"rejected ({str(e)[:80]})")
            continue
        raise SystemExit(f"p322_reducer selftest: machine {name} NOT rejected")

    print("p322_reducer selftest: positive fixture (built by the driver's "
          "own make_record)")
    fixture_recs = fixture()
    for i, rec in enumerate(fixture_recs[1:-1]):
        drv.validate_record(rec, f"fixture launch {i}")
    print("p322_reducer selftest ok: driver validate_record accepts EVERY "
          "fixture launch (full production judge record incl. "
          "pool/thp/anon_huge/user_ms/kernel_ms/faults suffix and #316 "
          "extras)")
    base = write_and_reduce(fixture())
    assert base["loss_list"] == [], \
        f"all-1 ratios must not produce losses: {base['loss_list']}"
    a = base["state"]
    assert not a["incomplete"] and a["n_records"] == 576
    assert "INCOMPLETE" not in base["report"]
    print("p322_reducer selftest ok: all ratios 1 => no LOSS")

    print("p322_reducer selftest: position balance checker")
    blocks = list(drv.planned_blocks_scenarios(("wild",), drv.SEEDS))
    good_counts = position_counts(blocks, fixture()[1:-1])
    validate_position_balance(good_counts)
    bad_counts = {cell: dict(cc) for cell, cc in good_counts.items()}
    bad_counts[("wild", 0.25, 1)][("sefer", 0)] = 1   # one launch moved away
    try:
        validate_position_balance(bad_counts)
    except ReduceError as e:
        assert "balanced rotation" in str(e), str(e)[:120]
        print("p322_reducer selftest ok: imbalance explicitly rejected by "
              f"validate_position_balance ({str(e)[:80]})")
    else:
        raise SystemExit("p322_reducer selftest: imbalance was NOT rejected "
                         "by validate_position_balance")

    r110 = {s: [math.log(1.10)] * 6 for s in drv.SEEDS}
    out = write_and_reduce(fixture(ratio=r110))
    ens = [l for l in out["loss_list"] if l["kind"] == "ensemble"]
    assert len(ens) == 2 and {e["scale"] for e in ens} == {0.25, 1.0}, \
        "1.10 on all seeds must be an ensemble LOSS at BOTH scales"
    for e in ens:
        assert e["point_ratio"] > 1.03 and e["ci95"][0] > 1
        assert e["abs_gap_ns_per_op"]["worst_seed"] > 0 \
            and e["abs_gap_ns_per_op"]["median_seed"] > 0
        for sel in e["raw_pairs"]:
            assert sel["selection"] in ("median", "worst", "median==worst")
            assert sel["seed"] in (e["median_seed"], e["worst_seed"])
            assert all(p["raw_index"] >= 0 for p in sel["pairs"])
        assert e["bin_sha256"] == BIN_SHA
    print("p322_reducer selftest ok: 1.10 on all seeds => LOSS")

    # ensemble raw_pairs must cover BOTH the median-nearest and the worst
    # seed when they differ (§8 #321), each tagged, deduplicated otherwise
    mw = {s: [math.log(1.02)] * 6 for s in drv.SEEDS}
    mw[1] = [math.log(1.20)] * 6
    out = write_and_reduce(fixture(ratio=mw))
    ens = [l for l in out["loss_list"] if l["kind"] == "ensemble"]
    assert len(ens) == 2, "1.02/1.20 mix must be an ensemble LOSS"
    for e in ens:
        assert e["median_seed"] != e["worst_seed"]
        sel = {s["selection"]: s["seed"] for s in e["raw_pairs"]}
        assert sel.get("median") == e["median_seed"] \
            and sel.get("worst") == e["worst_seed"] \
            and len(e["raw_pairs"]) == 2, \
            f"ensemble raw_pairs must carry median AND worst: {e['raw_pairs']}"
    print("p322_reducer selftest ok: ensemble raw_pairs carry median AND "
          "worst seed pairs (§8 #321)")

    # median seed must be nearest to the MEDIAN of the 16 seed ratios, not
    # nearest to the ensemble point (§8 #321): 0.9 x1, 1.0 x6, 2.5 x9 gives
    # median 2.5 but an ensemble point near 1.66, whose nearest seed is 1.0
    mwp = {1: 0.90, 3: 1.00, 5: 1.00, 7: 1.00, 9: 1.00, 11: 1.00, 13: 1.00,
           15: 2.50, 17: 2.50, 19: 2.50, 21: 2.50, 23: 2.50, 25: 2.50,
           27: 2.50, 29: 2.50, 31: 2.50}
    out = write_and_reduce(fixture(
        ns_override=lambda sc, scale, seed, rep, arm:
            100.0 * (mwp[seed] if arm == "sefer" else 1.0)))
    ens = [l for l in out["loss_list"] if l["kind"] == "ensemble"]
    assert len(ens) == 2, "0.9/1.0/2.5 mix must be an ensemble LOSS"
    for scale in (0.25, 1.0):
        a = out["analyses"][("wild", scale, PRIMARY_PAIR)]
        mid = a["median"]
        nearest_point = min(a["seed_gm"],
                            key=lambda s: abs(a["seed_gm"][s] - a["point"]))
        assert a["seed_gm"][a["median_seed"]] == 2.5, \
            f"median seed must sit at the 2.5 median: {a['seed_gm'][a['median_seed']]}"
        assert abs(a["seed_gm"][a["median_seed"]] - mid) \
            == min(abs(g - mid) for g in a["seed_gm"].values()), \
            "median_seed must be nearest to the median seed ratio"
        assert a["median_seed"] != nearest_point \
            and a["seed_gm"][nearest_point] == 1.0, \
            "control must differ from nearest-to-point (1.0 seed)"
        for e in ens:
            if e["scale"] != scale:
                continue
            assert e["median_seed"] == a["median_seed"] \
                and e["worst_seed"] == a["worst_seed"]
            if a["median_seed"] == a["worst_seed"]:
                assert [(s["selection"], s["seed"]) for s in e["raw_pairs"]] \
                    == [("median==worst", a["median_seed"])], \
                    "coinciding median/worst seeds must deduplicate"
            else:
                sel = {s["selection"]: s["seed"] for s in e["raw_pairs"]}
                assert sel.get("median") == a["median_seed"] \
                    and sel.get("worst") == a["worst_seed"]
    print("p322_reducer selftest ok: median_seed is nearest to the median "
          "seed ratio, not to the ensemble point")

    one_bad = {s: [0.0] * 6 for s in drv.SEEDS}
    one_bad[1] = [math.log(1.10)] * 6
    out = write_and_reduce(fixture(ratio=one_bad))
    assert not [l for l in out["loss_list"] if l["kind"] == "ensemble"], \
        "one bad seed must NOT be an ensemble LOSS"
    sd = [l for l in out["loss_list"] if l["kind"] == "seed"]
    assert len(sd) == 2 and {x["seed"] for x in sd} == {1}, \
        f"the bad seed must be marked (at both scales): {sd}"
    for x in sd:
        assert len(x["raw_pairs"]) == 1 \
            and x["raw_pairs"][0]["selection"] == "seed" \
            and x["raw_pairs"][0]["seed"] == 1 \
            and all(p["raw_index"] >= 0 for p in x["raw_pairs"][0]["pairs"])
        assert x["abs_gap_ns_per_op"]["worst_seed"] > 0 \
            and x["abs_gap_ns_per_op"]["median_seed"] >= 0
    print("p322_reducer selftest ok: one bad seed => ensemble not LOSS, "
          "seed marked")

    wide = {s: [0.0] * 6 for s in drv.SEEDS}
    logs = [0.30, 0.30, 0.30, -0.30, -0.30,
            6 * math.log(1.05) - (0.30 * 3 - 0.30 * 2)]
    assert abs(sum(logs) / 6 - math.log(1.05)) < 1e-12
    wide[1] = logs
    out = write_and_reduce(fixture(ratio=wide))
    assert not [l for l in out["loss_list"] if l["seed"] == 1], \
        "point 1.05 whose t interval includes 1 must not be marked"
    assert not [l for l in out["loss_list"] if l["kind"] == "ensemble"]
    print("p322_reducer selftest ok: point 1.05 with t interval containing "
          "1 => not LOSS")

    # incomplete partial run: whole blocks only, accepted with no score
    recs = fixture()
    half = recs[:1 + 40 * 3]
    half.append({"schema": SCHEMA, "family": "p322", "kind": "status",
                 "incomplete": True, "records": 40 * 3,
                 "planned_n": 576, "completed_blocks": 40})
    out = write_and_reduce(half)
    assert out["loss_list"] == [] and "INCOMPLETE" in out["report"]
    assert "no score" in out["report"].lower()
    print("p322_reducer selftest ok: incomplete partial accepted without "
          "score/LOSS")

    print("p322_reducer selftest: negative controls (proof of rejection)")
    recs = fixture()
    expect_reject("wrong checksum across arms",
                  set_judge(recs, 1 + 1, checksum=1))
    # all three arms of rep 2 share the WRONG checksum: triples stay
    # internally consistent, only the CROSS-REP oracle can catch this
    xrep = set_judge(set_judge(set_judge(fixture(), 1 + 3, checksum=999),
                               1 + 4, checksum=999),
                     1 + 5, checksum=999)
    expect_reject("checksum differing in ANOTHER rep of the same cell "
                  "(all arms consistent within the rep)", xrep)
    extra = fixture()
    extra[1 + 0]["harness_extra"] = 1
    expect_reject("unknown extra launch key (strict schema)", extra)
    tail0 = fixture()
    tail0[1 + 1]["stderr_tail"] = "x"
    expect_reject("stderr_tail on a successful launch", tail0)
    bad_ru = fixture()
    bad_ru[1 + 1]["rusage"] = dict(bad_ru[1 + 1]["rusage"], extra=1)
    expect_reject("unknown rusage key (strict schema)", bad_ru)
    nofam = fixture()
    del nofam[-1]["family"]
    expect_reject("status missing family (strict schema)", nofam)
    nocb = fixture()
    del nocb[-1]["completed_blocks"]
    expect_reject("status missing required key completed_blocks", nocb)
    noarms = fixture()
    del noarms[0]["arms"]
    expect_reject("manifest missing required key arms (strict schema)", noarms)
    nopos = fixture()
    del nopos[1 + 1]["pos"]
    expect_reject("launch missing required key pos (strict schema)", nopos)
    expect_reject("duplicate launch record",
                  recs[:1] + recs[1:3] + [recs[2]] + recs[4:])
    expect_reject("missing record in a complete run", recs[:1 + 3]
                  + recs[1 + 4:])
    bad_order = fixture()
    bad_order[1 + 1] = dict(bad_order[1 + 1], order="sys,sys,sys")
    expect_reject("imbalance/order (order field corrupted)", bad_order)
    bad_pos = fixture()
    bad_pos[1 + 1] = dict(bad_pos[1 + 1], pos=2, arm="mi")
    expect_reject("imbalance/order (pos/arm mismatch)", bad_pos)
    expect_reject("foreign THP token (never, not madvise)", fixture(),
                  MACHINE_FIXTURE.replace("always [madvise] never",
                                          "always [never] madvise"))
    expect_reject("unparseable THP raw line", fixture(),
                  MACHINE_FIXTURE.replace("always [madvise] never",
                                          "always madvise never"))
    expect_reject("unknown host class", fixture(),
                  MACHINE_FIXTURE.replace(
                      "cpu: INTEL(R) XEON(R) PLATINUM 8370C",
                      "cpu: Some(Virtual) CPU"))
    # 16 ints containing BOTH 4 and 5 (replace the odd 3 with the even 4):
    # eff(4) == eff(5) == 5, so the COLLISION branch — not the roster rule —
    # must fire, and the reason must say "alias collision"
    collide_seeds = [4 if s == 3 else s for s in drv.SEEDS]
    assert len(collide_seeds) == 16 and 4 in collide_seeds \
        and 5 in collide_seeds
    expect_reject("alias seed collision (4 vs 5 => effective 5)",
                  fixture(seeds=collide_seeds),
                  reason_contains="alias collision")
    zero = fixture()
    expect_reject("zero denominator (ns_per_op = 0)",
                  set_judge(zero, 1 + 2, ns_per_op=0))
    inf_r = fixture()
    expect_reject("non-finite ratio (ns_per_op = Infinity)",
                  set_judge(inf_r, 1 + 1, ns_per_op=float("inf")))
    over = set_judge(set_judge(fixture(), 1 + 0, ns_per_op=1e-308),
                     1 + 1, ns_per_op=1e308)
    expect_reject("overflow ratio from FINITE positive ns_per_op "
                  "(1e308 / 1e-308)", over)
    fail = fixture()
    fail[1 + 2] = dict(fail[1 + 2], exit=2,
                       judge=None,
                       stdout="panic: peak RSS exceeded\n",
                       stderr_tail="boom")
    expect_reject("failed judge launch (nonzero exit)", fail)
    rel = fixture()
    rel[1 + 0] = dict(rel[1 + 0], argv=["relative/g1_wild_judge", "wild",
                                        "sefer", "1", "1.0"])
    expect_reject("relative argv[0]", rel)
    print("p322_reducer selftest: all controls passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="p322 raw.jsonl or raw.jsonl.gz")
    ap.add_argument("--machine", help="machine.txt passport "
                                      "(default: machine.txt next to input)")
    ap.add_argument("--scenarios", help="comma-separated scenario list, must "
                                        "match the driver manifest")
    ap.add_argument("--report", help="Markdown report path (write / compare)")
    ap.add_argument("--csv", help="deterministic summary CSV (write / compare)")
    ap.add_argument("--losses", help="losses JSONL (write / compare)")
    ap.add_argument("--check", action="store_true",
                    help="byte-compare the freshly built report/CSV/losses "
                         "against the existing files without overwriting")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.input or not args.scenarios:
        ap.error("raw input and --scenarios are required (or --selftest)")
    scenarios = drv.parse_scenarios(args.scenarios)
    machine = args.machine or os.path.join(
        os.path.dirname(os.path.abspath(args.input)), "machine.txt")
    if args.check:
        assert args.report and args.csv and args.losses, \
            "--check requires ALL THREE artifact paths: --report, --csv " \
            "and --losses (the workflow passes all of them)"
        ok = check(args.input, machine, scenarios, args.report, args.csv,
                   args.losses)
        assert ok, f"--check: mismatch for {args.input}"
        print(f"p322 --check: ok ({args.input})")
        return
    id_, state, analyses, losses = reduce_all(args.input, machine, scenarios)
    md = build_report(state, id_, analyses, losses)
    sys.stdout.write(md)
    if args.report:
        with open(args.report, "w", encoding="utf8", newline="") as f:
            f.write(md)
    if args.csv:
        with open(args.csv, "w", encoding="utf8", newline="") as f:
            f.write(build_csv(state, analyses))
    if args.losses:
        with open(args.losses, "w", encoding="utf8", newline="") as f:
            f.write(build_losses_text(losses))
    if state["incomplete"]:
        print("p322_reducer: INCOMPLETE run accepted — no score, no LOSS")


if __name__ == "__main__":
    main()
