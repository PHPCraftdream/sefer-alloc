#!/usr/bin/env python3
"""P311 CI-only launch driver: zeroed/calloc + aligned-allocation paired slot.

One child process per external launch of the single release example binary
`p311_zeroed_aligned_judge <sefer|mi> <warm|fresh> <cell>` (runtime arm
argument — ONE binary for both arms, deliberately NOT two compile-time arm
builds). Every child is launched via `os.posix_spawn` and reaped with
`os.wait4`, recording rusage (user/system CPU, minor faults, peak RSS) and
the captured stdout (exactly one JSON line) as one JSONL record per launch.

Schedule: 9 repetitions x 14 cells (7 cells x warm/fresh), 4 launches per
(cell, rep): odd reps run sefer,mi,mi,sefer; even reps run
mi,sefer,sefer,mi — ABBA/BAAB rotation by rep parity. Never run locally;
invoked only by .github/workflows/g1-leafpool-paired.yml (measurement branch
variant).

usage: p311_driver.py --bin <path> --out raw.jsonl [--reps 9]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile

# (cell, size, align, zeroed) — mirrors CELLS in examples/p311_zeroed_aligned_judge.rs.
CELLS = [
    ("z16", 16, 1, True),
    ("z256", 256, 1, True),
    ("z4096", 4096, 1, True),
    ("z1048576", 1048576, 1, True),
    ("a64x64", 64, 64, False),
    ("a4096x64", 4096, 64, False),
    ("a4096x4096", 4096, 4096, False),
]
MODES = ("warm", "fresh")
SEQ_ODD = ("sefer", "mi", "mi", "sefer")
SEQ_EVEN = ("mi", "sefer", "sefer", "mi")
# Expected op counts of the judge per cell (OPS in
# examples/p311_zeroed_aligned_judge.rs): every launch of a cell must
# execute exactly this many alloc/free pairs.
CELL_OPS = {
    "z16": 655360,
    "z256": 655360,
    "a64x64": 655360,
    "z4096": 163840,
    "a4096x64": 163840,
    "a4096x4096": 163840,
    "z1048576": 5120,
}
# checksum is a 64-bit hash reported as a CANONICAL DECIMAL STRING (no JSON
# number: JS reducers lose precision above 2**53).
CHECKSUM_RE = re.compile(r"0|[1-9][0-9]*\Z")
JUDGE_FIELDS = ("arm", "workload", "cell", "size", "align", "mode",
                "ns_per_op", "ops", "allocs", "frees", "checksum")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p311_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p311_err_")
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
        "family": "p311",
        "arm": None,
        "rep": None,
        "pos": None,
        "order": None,
        "cell": None,
        "mode": None,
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


def validate(rec, where, size, align, zeroed):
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
    for f in JUDGE_FIELDS:
        if f not in data:
            raise SystemExit(f"{where}: judge JSON missing field {f}")
    if set(data) != set(JUDGE_FIELDS):
        raise SystemExit(f"{where}: unexpected judge fields {sorted(set(data) - set(JUDGE_FIELDS))}")
    if data["workload"] != "p311_zeroed_aligned":
        raise SystemExit(f"{where}: workload echo {data['workload']!r}")
    if data["arm"] != rec["arm"] or data["cell"] != rec["cell"] or data["mode"] != rec["mode"]:
        raise SystemExit(f"{where}: arm/cell/mode echo mismatch")
    if data["size"] != size or data["align"] != align:
        raise SystemExit(f"{where}: size/align echo mismatch")
    if data["ops"] != data["allocs"] or data["ops"] != data["frees"]:
        raise SystemExit(f"{where}: ops/allocs/frees disagree")
    expected_ops = CELL_OPS.get(data["cell"])
    if expected_ops is None:
        raise SystemExit(f"{where}: unknown cell {data['cell']!r}")
    if data["ops"] != expected_ops:
        raise SystemExit(
            f"{where}: cell {data['cell']} ops {data['ops']} != expected {expected_ops}")
    if not (isinstance(data["ns_per_op"], (int, float))
            and data["ns_per_op"] > 0
            and data["ns_per_op"] != float("inf")):
        raise SystemExit(f"{where}: bad ns_per_op {data['ns_per_op']!r}")
    # Reducer and judge require the checksum as a canonical decimal string
    # for ALL cells (zeroed or not); equality across arms is the reducer's
    # job — this only enforces the format.
    if not (isinstance(data["checksum"], str)
            and CHECKSUM_RE.fullmatch(data["checksum"])):
        raise SystemExit(
            f"{where}: cell {data['cell']!r} checksum must be a canonical "
            f"decimal string, got {data['checksum']!r}")


def run(out, bin_path, bin_sha, reps):
    with open(out, "w", encoding="utf8") as fo:
        n = 0
        for rep in range(1, reps + 1):
            order = "ABBA" if rep % 2 else "BAAB"
            seq = SEQ_ODD if rep % 2 else SEQ_EVEN
            for cell, size, align, zeroed in CELLS:
                for mode in MODES:
                    for pos, arm in enumerate(seq):
                        argv = [bin_path, arm, mode, cell]
                        rec = launch(argv, bin_sha)
                        rec.update(arm=arm, rep=rep, pos=pos, order=order,
                                   cell=cell, mode=mode)
                        validate(rec, f"p311 {cell}/{mode} rep {rep} pos {pos} {arm}",
                                 size, align, zeroed)
                        fo.write(json.dumps(rec) + "\n")
                        n += 1
                fo.flush()
            print(f"p311_driver: rep {rep}/{reps} done ({n} launches)", flush=True)
    print(f"p311_driver: wrote {out} ({n} launches = {reps} reps x {len(CELLS)} cells x {len(MODES)} modes x 4 arms)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True, help="path to the single p311 judge binary")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=9)
    args = ap.parse_args()
    if not os.path.isfile(args.bin):
        raise SystemExit(f"--bin {args.bin}: not a file")
    run(args.out, args.bin, sha256_file(args.bin), args.reps)


if __name__ == "__main__":
    main()
