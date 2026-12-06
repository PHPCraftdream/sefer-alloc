#!/usr/bin/env python3
"""Task #303 measurement runner (measurement branch only, never merged).

Spawns one judge process, reaps it with os.wait4 and records its resource
usage (user and kernel CPU from ru_utime/ru_stime, minor and major faults,
peak RSS as ru_maxrss, the wait4 contract) together with the judge's own JSON
record (last stdout line) and, when the oracle scenario ran, its ORACLE JSON
line from stderr. One process per measurement; never forks inside the judge.

usage: run_one.py -- <judge-binary> <scenario> <arm> <seed> <scale>
prints one JSON object on stdout; nonzero exit if the judge failed.
"""
import json
import os
import sys

def main():
    argv = sys.argv[1:]
    if not argv or argv[0] != "--":
        print("run_one.py: expected `--` before the judge command", file=sys.stderr)
        return 2
    cmd = argv[1:]
    out_r, out_w = os.pipe()
    err_r, err_w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(out_r)
        os.close(err_r)
        os.dup2(out_w, 1)
        os.dup2(err_w, 2)
        os.execv(cmd[0], cmd)
        os._exit(127)
    os.close(out_w)
    os.close(err_w)
    chunks_out, chunks_err = [], []
    with os.fdopen(out_r, "rb") as f:
        for line in f:
            chunks_out.append(line)
    with os.fdopen(err_r, "rb") as f:
        for line in f:
            chunks_err.append(line)
    _, status, ru = os.wait4(pid, 0)
    rec = {}
    oracle = None
    for raw in chunks_out:
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("{"):
            rec = json.loads(line)
    for raw in chunks_err:
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("ORACLE "):
            oracle = json.loads(line[len("ORACLE "):])
    rec["wait4"] = {
        "user_ms": round(ru.ru_utime * 1000),
        "kernel_ms": round(ru.ru_stime * 1000),
        "minflt": ru.ru_minflt,
        "majflt": ru.ru_majflt,
        "peak_rss": ru.ru_maxrss * 1024,
        "exit": os.waitstatus_to_exitcode(status),
    }
    if oracle is not None:
        rec["oracle"] = oracle
    print(json.dumps(rec))
    return 0 if rec.get("wait4", {}).get("exit") == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
