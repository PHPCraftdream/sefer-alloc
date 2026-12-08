#!/usr/bin/env python3
"""P337 judge-arms launch driver: ONE `p337_fault_probe` binary driven over
FIVE runtime allocator arms in fully balanced 120-permutation triplets, one
child process per external launch. P337 family — independent of the P313
driver/reducer (which are read-only references).

Every child is launched via `os.posix_spawn` and reaped with `os.wait4`,
recording rusage (user/system CPU, minor faults, peak RSS) and the captured
stdout as ONE JSONL record per launch, written and flushed line by line so
the FILE ORDER IS THE ACTUAL LAUNCH ORDER.

ARMS (lexicographic order — the canonical permutation basis):
  mi, sefer, sefer-alloc-only, sefer-realloc-move, sefer-usable-prefix

CELLS (the six existing P313 cells and their op counts, unchanged; the
baseline arm times exactly `phase.timed` for telemetry).
  z1m-warm                 5120 ops
  z1m-fresh                5120 ops
  realloc-x2-4mib-copied     16 ops
  realloc-x1p25-1mib-copied  32 ops
  realloc-x2-4mib-copied-warm     16 ops
  realloc-x1p25-1mib-copied-warm  32 ops

SCHEDULE: 9 repetitions (CLI --reps may lower this ONLY for smoke tests; the
strict reducer requires the full 9). Within each repetition the six cells run
in manifest order; for each (rep, cell) ALL 120 lexicographic permutations of
the five arms are launched, each as one ordered quintet of five records:
  slot_pos = cell_index*600 + permutation_index*5 + position (0..3599 per rep)
  records per rep = 6 * 600 = 3600; total at 9 reps = 32400.
The lexicographic 120-permutation list is fully balanced: each arm appears in
each quintet position exactly 24 times per (cell, rep) and every ordered arm
pair appears in both relative orders equally, so positional/warm-up bias
cancels symmetrically across arms instead of correlating with one of them.

Probe stdout contract (exactly ONE JSON line, strict schema — mirrors
examples/p337_fault_probe.rs `emit()`):
{arm, workload:"p337_fault_probe", cell, ops, ns_per_op, checksum,
 arm_catalog:[5 arm strings],
 phases:{setup,timed,teardown} each {minflt,majflt,utime_us,stime_us,
        rss_kb_delta,anon_huge_kb_delta,anon_huge_kb_end},
 sefer_stats: object|null,
 realloc:{moved,total,inplace_large,inplace_small,fastpath_decline,
          copied_bytes},
 thp_config: strict object|null,
 fresh_advice_telemetry: strict object|null}
`thp_config` is null for arm=mi; for every Sefer arm it is a strict object
with EXACT keys requested/resolved/process/config_conflicts_delta/
tuple_conflicts_delta/advised_bytes_delta/charged_bytes_delta; the three
tuples have exact keys {mode,min_bytes,budget_bytes,gradient,extent,origins};
`gradient` is the EXACT Rust `{:?}` Debug literal of the CAUTIOUS
`LargeThpGradient` (fields in declaration order down_shift, up_shift,
mean_shift, anchor_raw, floor_raw, gain_num, gain_den, curve).
`fresh_advice_telemetry` is null for arm=mi; for every Sefer arm (built with
bench-internals) it is an object with exact keys alloc/realloc_move, each
{attempts,submitted_bytes}. The driver enforces schema/echo only; the strict
arm-specific activation and config-oracle semantics live in the reducer.

Outer record identity: {family:"p337", arm, rep, pos, permutation, order,
cell, bin, bin_sha256, argv, exit, rusage:{utime_s,stime_s,minflt,maxrss_kb},
stdout, data, [stderr on nonzero exit]}.

usage: p337_driver.py --bin <p337_fault_probe> --out raw.jsonl [--reps 9]
"""
import argparse
import hashlib
import math
import itertools
import json
import os
import sys
import tempfile

ARMS = ("mi", "sefer", "sefer-alloc-only", "sefer-realloc-move",
        "sefer-usable-prefix")
# Canonical lexicographic 120-permutation list of all five arms.
PERMS = tuple(sorted(itertools.permutations(ARMS)))
assert len(PERMS) == 120
assert PERMS[0] == ARMS

CELLS = [
    ("z1m-warm", 5120),
    ("z1m-fresh", 5120),
    ("realloc-x2-4mib-copied", 16),
    ("realloc-x1p25-1mib-copied", 32),
    ("realloc-x2-4mib-copied-warm", 16),
    ("realloc-x1p25-1mib-copied-warm", 32),
]
CELL_OPS = dict(CELLS)
PHASES = ("setup", "timed", "teardown")
PHASE_FIELDS = ("minflt", "majflt", "utime_us", "stime_us",
                "rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end")
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
ARM_CATALOG = list(ARMS)
PROBE_FIELDS = ("arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "arm_catalog", "phases", "sefer_stats", "realloc",
                "thp_config", "fresh_advice_telemetry")
THP_CONFIG_KEYS = ("requested", "resolved", "process", "config_conflicts_delta",
                   "tuple_conflicts_delta", "advised_bytes_delta",
                   "charged_bytes_delta")
THP_TUPLE_KEYS = ("mode", "min_bytes", "budget_bytes", "gradient", "extent",
                  "origins")
TELEMETRY_KEYS = ("alloc", "realloc_move")
ORIGIN_KEYS = ("attempts", "submitted_bytes")
# Exact Rust Debug derive rendering of LargeThpGradient::CAUTIOUS
# (custom(2,5,5,0,214_748_365,5,4,LargeThpCurve::Linear)) as emitted by the
# producer's `{:?}`: fields in declaration order, curve variant `Linear`.
CAUTIOUS_GRADIENT_DEBUG = (
    "LargeThpGradient { down_shift: 2, up_shift: 5, mean_shift: 5, "
    "anchor_raw: 0, floor_raw: 214748365, gain_num: 5, gain_den: 4, "
    "curve: Linear }")
SLOT_PER_REP = len(CELLS) * len(PERMS) * len(ARMS)  # 3600


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p337_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p337_err_")
    try:
        pid = os.posix_spawn(
            argv[0], argv, os.environ.copy(),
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
    rec = {
        "family": "p337",
        "arm": None,
        "rep": None,
        "pos": None,
        "permutation": None,
        "order": None,
        "cell": None,
        "bin": os.path.basename(argv[0]),
        "bin_sha256": bin_sha,
        "argv": argv,
        "exit": exit_code,
        "rusage": {
            "utime_s": ru.ru_utime,
            "stime_s": ru.ru_stime,
            "minflt": ru.ru_minflt,
            "maxrss_kb": ru.ru_maxrss,
        },
        "stdout": out_text,
    }
    if exit_code != 0:
        rec["stderr"] = err_text[-4000:]
    return rec


def _nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _nonneg_int_or_null(v):
    return v is None or _nonneg_int(v)


def validate_probe(rec, where, expected_ops):
    """Strict stdout + parsed data contract for one p337 launch."""
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)
    lines = [l for l in rec["stdout"].splitlines() if l.strip()]
    if len(lines) != 1:
        raise SystemExit(f"{where}: expected exactly one stdout line, got {len(lines)}")
    try:
        data = json.loads(lines[0])
    except json.JSONDecodeError as e:
        raise SystemExit(f"{where}: stdout is not one JSON line: {e}")
    rec["data"] = data
    if not isinstance(data, dict):
        raise SystemExit(f"{where}: probe JSON is not an object")
    if set(data) != set(PROBE_FIELDS):
        raise SystemExit(f"{where}: probe fields must be exactly {PROBE_FIELDS}, "
                         f"got {sorted(data)}")
    if data["workload"] != "p337_fault_probe":
        raise SystemExit(f"{where}: workload echo {data['workload']!r}")
    arm = rec["arm"]
    if data["arm"] != arm or data["cell"] != rec["cell"]:
        raise SystemExit(f"{where}: arm/cell echo mismatch")
    if data["arm_catalog"] != ARM_CATALOG:
        raise SystemExit(f"{where}: arm_catalog {data['arm_catalog']!r} != {ARM_CATALOG}")
    if data["ops"] != expected_ops:
        raise SystemExit(f"{where}: cell {data['cell']} ops {data['ops']} "
                         f"!= expected {expected_ops}")
    if not isinstance(data["checksum"], str) or not data["checksum"]:
        raise SystemExit(f"{where}: checksum must be a non-empty string")
    nspo = data["ns_per_op"]
    if not (isinstance(nspo, (int, float)) and not isinstance(nspo, bool)
            and math.isfinite(nspo) and nspo > 0):
        raise SystemExit(f"{where}: ns_per_op must be a finite positive number "
                         f"(not bool), got {nspo!r}")
    phases = data["phases"]
    if not isinstance(phases, dict) or set(phases) != set(PHASES):
        raise SystemExit(f"{where}: phases must be exactly {PHASES}")
    for ph in PHASES:
        p = phases[ph]
        if not isinstance(p, dict) or set(p) != set(PHASE_FIELDS):
            raise SystemExit(f"{where}: phase {ph} fields must be exactly {PHASE_FIELDS}")
        nullable = ("rss_kb_delta", "anon_huge_kb_delta", "anon_huge_kb_end")
        for k in PHASE_FIELDS:
            if k in nullable:
                ok = _nonneg_int_or_null(p[k])
            else:
                ok = _nonneg_int(p[k])
            if not ok:
                raise SystemExit(f"{where}: phase {ph}.{k} must be "
                                 f"{'a non-negative integer or null' if k in nullable else 'a non-null non-negative integer'}, "
                                 f"got {p[k]!r}")
    r = data["realloc"]
    if not isinstance(r, dict) or set(r) != set(REALLOC_FIELDS):
        raise SystemExit(f"{where}: realloc fields must be exactly {REALLOC_FIELDS}")
    for k in ("moved", "total"):
        if not _nonneg_int(r[k]):
            raise SystemExit(f"{where}: realloc {k}={r[k]!r} must be a non-negative integer")
    for k in ("inplace_large", "inplace_small", "fastpath_decline"):
        v = r[k]
        if arm == "mi":
            if v is not None:
                raise SystemExit(f"{where}: realloc {k} must be null for mi, got {v!r}")
        elif not _nonneg_int(v):
            raise SystemExit(f"{where}: realloc {k}={v!r} must be a non-negative int for sefer")
    if r["copied_bytes"] is not None:
        raise SystemExit(f"{where}: realloc copied_bytes must be null, got {r['copied_bytes']!r}")
    # sefer_stats: non-null non-negative-int object (except large_cache_misses,
    # always null) for ALL FOUR Sefer arms; exactly null for mi.
    if arm == "mi":
        if data["sefer_stats"] is not None:
            raise SystemExit(f"{where}: mi sefer_stats must be null, got {data['sefer_stats']!r}")
    else:
        c = data["sefer_stats"]
        if not isinstance(c, dict) or not c:
            raise SystemExit(f"{where}: {arm} sefer_stats must be a non-empty object")
        for k, v in c.items():
            if k == "large_cache_misses":
                if v is not None:
                    raise SystemExit(f"{where}: sefer_stat large_cache_misses must be null")
            elif not _nonneg_int(v):
                raise SystemExit(f"{where}: sefer_stat {k}={v!r} must be a non-negative integer")
    # thp_config: strict object for every Sefer arm, exactly null for mi.
    tc = data["thp_config"]
    if arm == "mi":
        if tc is not None:
            raise SystemExit(f"{where}: thp_config must be null for mi, got {tc!r}")
    else:
        if not isinstance(tc, dict) or set(tc) != set(THP_CONFIG_KEYS):
            raise SystemExit(f"{where}: thp_config keys must be exactly {THP_CONFIG_KEYS}")
        for k in ("requested", "resolved", "process"):
            t = tc[k]
            if not isinstance(t, dict) or set(t) != set(THP_TUPLE_KEYS):
                raise SystemExit(f"{where}: thp_config.{k} keys must be exactly {THP_TUPLE_KEYS}")
            if t["mode"] != "Always":
                raise SystemExit(f"{where}: thp_config.{k}.mode must be 'Always', got {t['mode']!r}")
            for kk in ("min_bytes", "budget_bytes"):
                if not _nonneg_int(t[kk]):
                    raise SystemExit(f"{where}: thp_config.{k}.{kk} must be a non-negative integer")
            if t["gradient"] != CAUTIOUS_GRADIENT_DEBUG:
                raise SystemExit(f"{where}: thp_config.{k}.gradient must be the "
                                 f"exact CAUTIOUS Debug literal, got {t['gradient']!r}")
            for kk in ("extent", "origins"):
                if not isinstance(t[kk], str) or not t[kk]:
                    raise SystemExit(f"{where}: thp_config.{k}.{kk} must be a non-empty string")
        for k in ("config_conflicts_delta", "tuple_conflicts_delta"):
            if not _nonneg_int(tc[k]) or tc[k] != 0:
                raise SystemExit(f"{where}: thp_config.{k} must be the integer 0, got {tc[k]!r}")
        for k in ("advised_bytes_delta", "charged_bytes_delta"):
            if not _nonneg_int(tc[k]):
                raise SystemExit(f"{where}: thp_config.{k} must be a non-negative integer")
    # fresh_advice_telemetry: strict per-origin object for every Sefer arm
    # (bench-internals build), exactly null for mi.
    te = data["fresh_advice_telemetry"]
    if arm == "mi":
        if te is not None:
            raise SystemExit(f"{where}: fresh_advice_telemetry must be null for mi, got {te!r}")
    else:
        if not isinstance(te, dict) or set(te) != set(TELEMETRY_KEYS):
            raise SystemExit(f"{where}: fresh_advice_telemetry keys must be exactly "
                             f"{TELEMETRY_KEYS}")
        for origin in TELEMETRY_KEYS:
            o = te[origin]
            if not isinstance(o, dict) or set(o) != set(ORIGIN_KEYS):
                raise SystemExit(f"{where}: telemetry {origin} keys must be exactly {ORIGIN_KEYS}")
            for k in ORIGIN_KEYS:
                if not _nonneg_int(o[k]):
                    raise SystemExit(f"{where}: telemetry {origin}.{k} must be a "
                                     f"non-negative integer, got {o[k]!r}")


def run(out, probe_bin, probe_sha, reps):
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            for ci, (cell, ops) in enumerate(CELLS):
                for pi, perm in enumerate(PERMS):
                    for pos, arm in enumerate(perm):
                        argv = [probe_bin, arm, cell]
                        rec = launch(argv, probe_sha)
                        rec.update(family="p337", arm=arm, rep=rep, pos=pos,
                                   permutation=pi, order=",".join(perm),
                                   cell=cell, slot_pos=ci * 600 + pi * 5 + pos)
                        validate_probe(rec,
                                       f"p337 {cell} rep {rep} perm {pi} pos {pos} {arm}",
                                       ops)
                        fo.write(json.dumps(rec) + "\n")
                        fo.flush()
                        n += 1
            print(f"p337_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    want = reps * SLOT_PER_REP
    print(f"p337_driver: wrote {out} ({n} launches = {reps} reps x {len(CELLS)} cells x "
          f"120 permutations x 5 arms; expect {want})")
    if n != want:
        raise SystemExit(f"launch count {n} != expected {want}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True,
                    help="path to the single p337_fault_probe binary")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=9,
                    help="repetitions (default 9; the strict reducer REQUIRES 9 — "
                         "lower this only for smoke tests)")
    args = ap.parse_args()
    if not os.path.isfile(args.bin):
        raise SystemExit(f"{args.bin}: not a file")
    if args.reps < 1:
        raise SystemExit("--reps must be >= 1")
    run(args.out, args.bin, sha256_file(args.bin), args.reps)


if __name__ == "__main__":
    main()
