#!/usr/bin/env python3
"""T724 numbers (docs/perf/T724_PREREG.md). usage: t724_derive.py RAW_DIR | --selftest
RAW_DIR holds linux-<host>.jsonl: the probe line plus "arm" and "round"."""
import json
import math
import statistics
import sys
from pathlib import Path

T95 = {4: 3.182, 5: 2.776, 6: 2.571}
READ = {"dense": (("chain_ns", None), ("dense_ns", 1.05)),
        "stopped": (("chain_ns", None), ("rss", 1.10), ("maps", 1.10), ("va", None))}


def judge(hosts):
    """hosts: {host: rows}; returns (mode, field, valid, ci, median fast, median room, word)."""
    out = []
    for mode, fields in READ.items():
        for field, bound in fields:
            ratios, fast, room = [], [], []
            for rows in hosts.values():
                med = {a: statistics.median(r[field] for r in rows if r["mode"] == mode and r["arm"] == a)
                       for a in ("fast", "room", "again")}
                fast.append(med["fast"])
                room.append(med["room"])
                if 0.97 <= med["again"] / med["fast"] <= 1.03:
                    ratios.append(math.log(med["room"] / med["fast"]))
            n, ci, word = len(ratios), None, "OPEN: %d valid hosts" % len(ratios)
            if n >= 4:
                m, h = statistics.fmean(ratios), T95[n] * statistics.stdev(ratios) / math.sqrt(n)
                ci = tuple(math.exp(x) for x in (m, m - h, m + h))
                word = "reported" if bound is None else "HOLDS" if ci[2] <= bound else "BROKEN"
            out.append((mode, field, n, ci, statistics.median(fast), statistics.median(room), word))
    return out


def table(cells):
    out = ["| mode | value | hosts | room / fast | fast | room | result |", "|---|---|---:|---|---:|---:|---|"]
    for mode, field, n, ci, f, r, word in cells:
        k, u = (1e6, " ms") if field.endswith("_ns") else (2**20, " MiB") if field in ("va", "rss") else (1, "")
        text = "%.3f [%.3f; %.3f]" % ci if ci else "-"
        out.append("| %s | %s | %d | %s | %.1f%s | %.1f%s | %s |" % (mode, field, n, text, f / k, u, r / k, u, word))
    return "\n".join(out)


def selftest():
    def rows(room, again=1.0):
        return [dict(mode=m, arm=a, chain_ns=9e6, dense_ns=1e7 * k, rss=1e8, maps=100, va=4e9 * (2 if a == "room" else 1))
                for m in READ for a, k in (("fast", 1), ("room", room), ("again", again)) for _ in range(3)]
    word = lambda room, again=1.0: {c[1]: c[-1] for c in judge({h: rows(room * (1 + h / 1000), again) for h in range(6)})
                                    if c[0] == "dense"}["dense_ns"]
    assert word(1.0) == "HOLDS" and word(1.08) == "BROKEN" and word(1.0, 1.05).startswith("OPEN")
    print("t724_derive selftest: ok")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        selftest()
    else:
        print(table(judge({f.stem: [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
                           for f in sorted(Path(sys.argv[1]).glob("*.jsonl"))})))
