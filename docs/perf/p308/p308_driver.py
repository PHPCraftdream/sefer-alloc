#!/usr/bin/env python3
"""P308 CI-only launch helper: one child process per external arm launch, os.wait4
rusage (user/system CPU, minor faults, peak RSS) and captured stdout per child,
one JSONL record per launch. Never run locally; invoked only by
.github/workflows/g1-leafpool-paired.yml. Reads binary paths, writes records.

usage: p308_driver.py --family rp2|mt|realloc|btp --out raw.jsonl --bin name=path [--bin ...]
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile

SHAPES = [(4, 64), (16, 64), (64, 64), (16, 1024)]
MT_CELLS = [(wl, t) for wl in ("larson", "mstress") for t in (1, 4)]
MT_STEPS = "100000"
BTP_ARGS = ["50", "2", "steady"]
REALLOC_CELLS = 12


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def launch(argv, bin_sha):
    fd_out, p_out = tempfile.mkstemp(prefix="p308_out_")
    fd_err, p_err = tempfile.mkstemp(prefix="p308_err_")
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
        "family": None,
        "arm": None,
        "rep": None,
        "pos": None,
        "order": None,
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


def expect_exit0(rec, where):
    if rec["exit"] != 0:
        sys.stderr.write(f"{where}: exit {rec['exit']}: {rec.get('stderr', '')}\n")
        raise SystemExit(3)


def run_rp2(rec_out, bins, reps):
    seq_abba = ["clean", "mi", "mi", "clean"]
    seq_baab = ["mi", "clean", "clean", "mi"]
    for rep in range(1, reps + 1):
        seed = 0x5EED0000 + rep
        for s, bs in SHAPES:
            cell = f"total_S{s}_B{bs}"
            order = "ABBA" if rep % 2 else "BAAB"
            for pos, arm in enumerate(seq_abba if order == "ABBA" else seq_baab):
                argv = [bins[arm], str(s), str(bs), str(seed), "total"]
                rec = launch(argv, bins[f"sha_{arm}"])
                rec.update(family="rp2", arm=arm, rep=rep, pos=pos, order=order, cell=cell)
                expect_exit0(rec, f"rp2 {cell} rep {rep} {arm}")
                lines = [l for l in rec["stdout"].splitlines() if l.strip()]
                if len(lines) != 1:
                    raise SystemExit(f"rp2 {cell} rep {rep} {arm}: expected one JSON record, got {len(lines)}")
                try:
                    rec["data"] = json.loads(lines[0])
                except json.JSONDecodeError as e:
                    raise SystemExit(f"rp2 {cell} rep {rep} {arm}: bad JSON: {e}")
                for f in ("seed", "input_checksum", "output_checksum"):
                    if not isinstance(rec["data"].get(f), str):
                        raise SystemExit(f"rp2 {cell} rep {rep} {arm}: {f} must be a decimal string")
                if rec["data"]["seed"] != str(seed):
                    raise SystemExit(f"rp2 {cell} rep {rep} {arm}: seed echo mismatch")
                rec_out.write(json.dumps(rec) + "\n")
            argv = [bins["oracle"], str(s), str(bs), str(seed), "total"]
            rec = launch(argv, bins["sha_oracle"])
            rec.update(family="rp2", arm="oracle", rep=rep, pos=4, order="oracle", cell=cell)
            expect_exit0(rec, f"rp2 {cell} rep {rep} oracle")
            lines = [l for l in rec["stdout"].splitlines() if l.strip()]
            if len(lines) != 1:
                raise SystemExit(f"rp2 {cell} rep {rep} oracle: expected one JSON record")
            rec["data"] = json.loads(lines[0])
            rec_out.write(json.dumps(rec) + "\n")
        print(f"rp2 rep {rep}/{reps} done", flush=True)


def run_mt(rec_out, bins, reps):
    seq_abba = ["sefer", "mimalloc", "mimalloc", "sefer"]
    seq_baab = ["mimalloc", "sefer", "sefer", "mimalloc"]
    for wl, threads in MT_CELLS:
        cell = f"{wl}_T{threads}"
        for rep in range(1, reps + 1):
            order = "ABBA" if rep % 2 else "BAAB"
            seq = seq_abba if order == "ABBA" else seq_baab
            for pos, arm in enumerate(seq):
                argv = [bins[arm], arm, wl, MT_STEPS, str(threads)]
                rec = launch(argv, bins[f"sha_{arm}"])
                rec.update(family="mt", arm=arm, rep=rep, pos=pos, order=order, cell=cell)
                expect_exit0(rec, f"mt {cell} rep {rep} {arm}")
                lines = [l for l in rec["stdout"].splitlines() if l.strip()]
                if len(lines) != 1:
                    raise SystemExit(f"mt {cell} rep {rep} {arm}: expected one output line")
                toks = lines[0].split()
                if len(toks) != 2 or toks[0] != arm:
                    raise SystemExit(f"mt {cell} rep {rep} {arm}: bad output {lines[0]!r}")
                rec["ops_per_sec"] = float(toks[1])
                rec_out.write(json.dumps(rec) + "\n")
        print(f"mt cell {cell} done ({reps} reps)", flush=True)


def run_realloc(rec_out, bins, reps):
    seq_abba = ["sefer", "mimalloc", "mimalloc", "sefer"]
    seq_baab = ["mimalloc", "sefer", "sefer", "mimalloc"]
    for rep in range(1, reps + 1):
        order = "ABBA" if rep % 2 else "BAAB"
        seq = seq_abba if order == "ABBA" else seq_baab
        for pos, arm in enumerate(seq):
            argv = [bins[arm], "--allocator", arm, "--samples", "1"]
            rec = launch(argv, bins[f"sha_{arm}"])
            rec.update(family="realloc", arm=arm, rep=rep, pos=pos, order=order, cell="realloc")
            expect_exit0(rec, f"realloc rep {rep} {arm}")
            samples = []
            for line in rec["stdout"].splitlines():
                if line.startswith("SAMPLE,"):
                    c = line.split(",")
                    if len(c) != 7:
                        raise SystemExit(f"realloc rep {rep} {arm}: bad SAMPLE line")
                    samples.append([c[1], c[2], int(c[3]), int(c[4]), int(c[5]), int(c[6])])
            if len(samples) != REALLOC_CELLS:
                raise SystemExit(f"realloc rep {rep} {arm}: {len(samples)} SAMPLE lines, want {REALLOC_CELLS}")
            rec["samples"] = samples
            rec_out.write(json.dumps(rec) + "\n")
        print(f"realloc rep {rep}/{reps} done", flush=True)


def run_btp(rec_out, bins, reps):
    for rep in range(1, reps + 1):
        argv = [bins["mixed"]] + BTP_ARGS
        rec = launch(argv, bins["sha_mixed"])
        rec.update(family="btp", arm="mixed", rep=rep, pos=rep - 1, order="in-process", cell="btp")
        expect_exit0(rec, f"btp rep {rep}")
        rows = []
        for line in rec["stdout"].splitlines():
            if line.strip():
                rows.append(json.loads(line))
        if not rows:
            raise SystemExit(f"btp rep {rep}: no output rows")
        rec["rows"] = rows
        rec_out.write(json.dumps(rec) + "\n")
        print(f"btp rep {rep}/{reps} done", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["rp2", "mt", "realloc", "btp"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--bin", action="append", default=[], metavar="name=path")
    ap.add_argument("--reps", type=int, default=9)
    args = ap.parse_args()
    bins = {}
    for spec in args.bin:
        name, _, path = spec.partition("=")
        if not path or not os.path.isfile(path):
            raise SystemExit(f"--bin {spec}: not a file")
        bins[name] = path
        bins[f"sha_{name}"] = sha256_file(path)
    need = {
        "rp2": ["clean", "mi", "oracle"],
        "mt": ["sefer", "mimalloc"],
        "realloc": ["sefer", "mimalloc"],
        "btp": ["mixed"],
    }[args.family]
    for n in need:
        if n not in bins:
            raise SystemExit(f"--bin {n}=... is required for family {args.family}")
    with open(args.out, "w", encoding="utf8") as rec_out:
        {"rp2": run_rp2, "mt": run_mt, "realloc": run_realloc, "btp": run_btp}[args.family](rec_out, bins, args.reps)
    print(f"p308_driver: family={args.family} wrote {args.out}")


if __name__ == "__main__":
    main()
