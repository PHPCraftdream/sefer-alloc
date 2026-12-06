#!/usr/bin/env python3
"""P313 CI-only launch driver: fault-profile paired slot (Sefer vs mimalloc).

One child process per external launch of the single release example binary
`p313_fault_probe <sefer|mi> <cell>` (runtime arm argument — ONE binary for
both arms, deliberately NOT two compile-time arm builds). Every child is
launched via `os.posix_spawn` and reaped with `os.wait4`, recording rusage
(user/system CPU, minor faults, peak RSS) and the captured stdout (exactly
one JSON line) as one JSONL record per launch.

Schedule: 9 repetitions x 6 cells, 4 launches per (cell, rep): odd reps run
sefer,mi,mi,sefer; even reps run mi,sefer,sefer,mi — ABBA/BAAB rotation by
rep parity. 4 x 9 x 6 = 216 launches total. Never run locally; invoked only
by the p313 slot of .github/workflows/g1-leafpool-paired.yml (measurement
branch variant).

CELL MANIFEST (must be mirrored EXACTLY by the probe; the probe echoes the
cell name and the per-cell op count, and the driver enforces both):
  z1m-warm                 5120 ops — 5120 zeroed 1 MiB alloc/free pairs, warm heap
  z1m-fresh                5120 ops — same, fresh heap per phase
  realloc-x2-4mib-copied     16 ops — ONE realloc chain: 16 x2 steps from 64 B to 4 MiB
  realloc-x1p25-1mib-copied  32 ops — ONE realloc chain: 32 x1.25 steps from 64 B
                             (r34_23 max_steps=32; stops at ~80 KiB, below the
                             1 MiB target — the cap is preserved, not the target)
  realloc-x2-4mib-copied-warm     16 ops — same 16-step x2 chain; SETUP first runs
                                  an untimed partial warmup: one full geometric
                                  x2 realloc chain 64 B -> 1 MiB, no canary (its
                                  faults/CPU are charged to the setup phase)
  realloc-x1p25-1mib-copied-warm  32 ops — same 32-step x1.25 chain with the same
                                  untimed setup warmup; the timed region is still
                                  ONE copied chain seeded at 64 B, as cold
NOTE: the warmup is PARTIAL (only the x2-to-1MiB realloc chain; NOT the z1m
oscillation or neighbour-pressure patterns). Cold cells are unchanged.
"ops" = number of probe-measured operations: one zeroed alloc/free pair, or
one realloc step of the chain. The probe reports ops in its JSON; anything
else is a hard driver error.

Probe stdout JSON contract (exactly one line):
{arm, workload:"p313_fault_probe", cell, ops, ns_per_op, checksum,
 phases:{setup:{minflt,majflt,utime_us,stime_us},
         timed:{minflt,majflt,utime_us,stime_us},
         teardown:{minflt,majflt,utime_us,stime_us}},
 sefer_stats:{...}|null,
 realloc:{moved,total,inplace_large,inplace_small,fastpath_decline,
          copied_bytes}}
`sefer_stats` is the sefer alloc-stats counter object for arm=sefer and MUST
be null for arm=mi. Every sefer_stats value is a non-negative integer EXCEPT
`large_cache_misses` which is always null (no such AllocStats counter).
Per-phase minflt/majflt/utime_us/stime_us are integer
microseconds (getrusage around each phase); the driver's wait4 rusage covers
the whole child. `realloc`: `moved`/`total` are non-negative integers for
both arms (zero cells report 0); `inplace_large`/`inplace_small`/
`fastpath_decline` are non-negative integers for arm=sefer and null for
arm=mi (Sefer-only dbg counters); `copied_bytes` is ALWAYS null (no exact
generic copy-bytes counter). `checksum` is a non-empty workload integrity
string echoed by the probe.

usage: p313_driver.py --bin <path> --out raw.jsonl [--reps 9]
"""
import argparse
import json
import os
import sys
import tempfile

# (cell, expected ops) — mirrors the CELL MANIFEST above and the CELLS/OPS of
# examples/p313_fault_probe.rs.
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
PHASE_FIELDS = ("minflt", "majflt", "utime_us", "stime_us")
REALLOC_FIELDS = ("moved", "total", "inplace_large", "inplace_small",
                  "fastpath_decline", "copied_bytes")
SEQ_ODD = ("sefer", "mi", "mi", "sefer")
SEQ_EVEN = ("mi", "sefer", "sefer", "mi")
PROBE_FIELDS = ("arm", "workload", "cell", "ops", "ns_per_op", "checksum",
                "phases", "sefer_stats", "realloc")


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p313_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p313_err_")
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
        "family": "p313",
        "arm": None,
        "rep": None,
        "pos": None,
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


def validate(rec, where, expected_ops):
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
        raise SystemExit(f"{where}: judge JSON is not an object")
    for f in PROBE_FIELDS:
        if f not in data:
            raise SystemExit(f"{where}: probe JSON missing field {f}")
    if set(data) != set(PROBE_FIELDS):
        raise SystemExit(f"{where}: unexpected probe fields {sorted(set(data) - set(PROBE_FIELDS))}")
    if data["workload"] != "p313_fault_probe":
        raise SystemExit(f"{where}: workload echo {data['workload']!r}")
    if data["arm"] != rec["arm"] or data["cell"] != rec["cell"]:
        raise SystemExit(f"{where}: arm/cell echo mismatch")
    if data["ops"] != expected_ops:
        raise SystemExit(
            f"{where}: cell {data['cell']} ops {data['ops']} != expected {expected_ops}")
    if not isinstance(data["checksum"], str) or not data["checksum"]:
        raise SystemExit(f"{where}: checksum must be a non-empty string")
    if not (isinstance(data["ns_per_op"], (int, float))
            and data["ns_per_op"] > 0
            and data["ns_per_op"] != float("inf")):
        raise SystemExit(f"{where}: bad ns_per_op {data['ns_per_op']!r}")
    phases = data["phases"]
    if not isinstance(phases, dict) or set(phases) != set(PHASES):
        raise SystemExit(f"{where}: phases must be exactly {PHASES}, got {sorted(phases) if isinstance(phases, dict) else phases!r}")
    for ph in PHASES:
        p = phases[ph]
        if not isinstance(p, dict) or set(p) != set(PHASE_FIELDS):
            raise SystemExit(f"{where}: phase {ph} fields must be exactly {PHASE_FIELDS}")
        for k in PHASE_FIELDS:
            v = p[k]
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise SystemExit(f"{where}: phase {ph}.{k} must be a non-negative integer, got {v!r}")
    r = data["realloc"]
    if not isinstance(r, dict) or set(r) != set(REALLOC_FIELDS):
        raise SystemExit(f"{where}: realloc fields must be exactly {REALLOC_FIELDS}")
    # moved/total: plain non-negative integers for BOTH arms.
    for k in ("moved", "total"):
        v = r[k]
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise SystemExit(f"{where}: realloc {k}={v!r} must be a non-negative integer")
    # Sefer-only path counters: non-negative int for sefer, null for mi.
    for k in ("inplace_large", "inplace_small", "fastpath_decline"):
        v = r[k]
        if rec["arm"] == "mi":
            if v is not None:
                raise SystemExit(f"{where}: realloc {k} must be null for mi, got {v!r}")
        elif not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise SystemExit(f"{where}: realloc {k}={v!r} must be a non-negative int for sefer")
    if r["copied_bytes"] is not None:
        raise SystemExit(f"{where}: realloc copied_bytes must be null, got {r['copied_bytes']!r}")
    # sefer must report sefer_stats alloc-stats counters; mi must report exactly null.
    if rec["arm"] == "sefer":
        c = data["sefer_stats"]
        if not isinstance(c, dict) or not c:
            raise SystemExit(f"{where}: sefer sefer_stats must be a non-empty object")
        for k, v in c.items():
            if k == "large_cache_misses":
                if v is not None:
                    raise SystemExit(f"{where}: sefer_stat large_cache_misses must be null")
            elif not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise SystemExit(f"{where}: sefer_stat {k}={v!r} must be a non-negative integer")
    else:
        if data["sefer_stats"] is not None:
            raise SystemExit(f"{where}: mi sefer_stats must be null, got {data['sefer_stats']!r}")


def run(out, bin_path, bin_sha, reps):
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            order = "ABBA" if rep % 2 else "BAAB"
            seq = SEQ_ODD if rep % 2 else SEQ_EVEN
            for cell, ops in CELLS:
                for pos, arm in enumerate(seq):
                    argv = [bin_path, arm, cell]
                    rec = launch(argv, bin_sha)
                    rec.update(arm=arm, rep=rep, pos=pos, order=order, cell=cell)
                    validate(rec, f"p313 {cell} rep {rep} pos {pos} {arm}", ops)
                    fo.write(json.dumps(rec) + "\n")
                    n += 1
                fo.flush()
            print(f"p313_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    print(f"p313_driver: wrote {out} ({n} launches = {reps} reps x {len(CELLS)} cells x 4 arms; "
          f"expect {reps * len(CELLS) * 4})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True, help="path to the single p313_fault_probe binary")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=9)
    args = ap.parse_args()
    if not os.path.isfile(args.bin):
        raise SystemExit(f"--bin {args.bin}: not a file")
    run(args.out, args.bin, sha256_file(args.bin), args.reps)


if __name__ == "__main__":
    main()
