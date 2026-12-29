#!/usr/bin/env python3
"""T721 verdict (docs/perf/T721_PREREG.md).

usage: t721_derive.py RAW_DIR [--csv FILE] [--check REPORT] | --selftest
RAW_DIR holds <system>-<host>.jsonl[.gz]: the harness line plus "arm" and "round".
"""
import csv
import gzip
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

T95 = {4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365}
MIN_HOSTS, CONTROL, TOTAL_UPPER = 4, (0.97, 1.03), 1.05
PEAK_RATIO, PEAK_EXCESS = 1.10, 64 << 20
ROUNDS = 12
# Reclaimed records that are not among the counted blocks (T721_RESULTS.md, "The check").
SURPLUS = 2


def total(r):
    t = r["window_ns"] + r["exit_ns"]
    if r["mode"] == "late":
        t += r["late_ns"] + r["next_window_ns"] + r["next_exit_ns"]
    return t


def pooled(ratios):
    logs = [math.log(x) for x in ratios]
    mean = statistics.fmean(logs)
    half = T95[len(logs)] * statistics.stdev(logs) / math.sqrt(len(logs))
    return math.exp(mean), math.exp(mean - half), math.exp(mean + half)


def activation(diag, segments, calls, mode):
    bad = []
    for r in diag:
        got = r["got_window"] + r["got_exit"] + r["got_next"]
        if not 0 <= r["got_before"] + got - r["freed"] - r["late"] <= SURPLUS:
            bad.append("records left")
        if (mode, segments, calls) == ("early", 64, 1) and (r["got_exit"] > 0) != r["bounded"]:
            bad.append("exit records of bounded=%s: %d" % (r["bounded"], r["got_exit"]))
    return bad if len(diag) >= 2 else ["no diagnostic run"]


def judge(rows):
    """rows: harness lines with "system", "host", "arm", "round"."""
    cells = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for r in rows:
        cells[(r["system"], r["mode"], r["segments"], r["calls"])][r["host"]][r["arm"]].append(r)
    out = []
    for key, hosts in sorted(cells.items()):
        system, mode, segments, calls = key
        med = lambda rs, f: statistics.median(f(r) for r in rs)
        ratios, exits, windows, breach, act = [], [], [], [], []
        for host, arms in sorted(hosts.items()):
            for a in ("fast", "bounded", "again"):
                assert len(arms[a]) == ROUNDS, (key, host, a, len(arms[a]))
            act += activation(arms["diag-fast"] + arms["diag-bounded"], segments, calls, mode)
            for field in ("idle_rss", "end_rss"):
                b, f = (med(arms[a], lambda r: r[field]) for a in ("bounded", "fast"))
                if f and b / f > PEAK_RATIO and b - f > PEAK_EXCESS:
                    breach.append("%s host %s: %.0f against %.0f MiB" % (field, host, b / 2**20, f / 2**20))
            base = med(arms["fast"], total)
            if CONTROL[0] <= med(arms["again"], total) / base <= CONTROL[1]:
                ratios.append(med(arms["bounded"], total) / base)
            exits.append([med(arms[a], lambda r: r["exit_ns"]) / 1e6 for a in ("fast", "bounded")])
            windows.append([med(arms[a], lambda r: r["longest_ns"]) / 1e6 for a in ("fast", "bounded")])
        ci = pooled(ratios) if len(ratios) >= MIN_HOSTS else None
        if act:
            word = "NO DECISION: " + "; ".join(sorted(set(act)))
        elif breach:
            word = "BROKEN: " + "; ".join(breach)
        elif ci is None:
            word = "OPEN: %d valid hosts of %d" % (len(ratios), MIN_HOSTS)
        else:
            word = "HOLDS" if ci[2] <= TOTAL_UPPER else "BROKEN: total"
        worst = lambda pairs, i: max(p[i] for p in pairs)
        out.append(dict(system=system, mode=mode, segments=segments, calls=calls, hosts=len(ratios),
                        total=ci and "%.3f" % ci[0], low=ci and "%.3f" % ci[1], high=ci and "%.3f" % ci[2],
                        exit_fast_ms="%.3f" % statistics.median(p[0] for p in exits),
                        exit_bounded_ms="%.3f" % statistics.median(p[1] for p in exits),
                        longest_fast_ms="%.3f" % worst(windows, 0), longest_bounded_ms="%.3f" % worst(windows, 1),
                        result=word))
    return out


def outcome(cells):
    words = [c["result"].split(":")[0] for c in cells]
    for w in ("BROKEN", "NO DECISION", "OPEN"):
        if w in words:
            return "%s in %d of %d cells" % (w, words.count(w), len(words))
    return "ALL RULES HOLD in %d cells" % len(words)


def table(cells):
    lines = ["| system | mode | segments | calls | hosts | total, bounded / fast | exit, ms: fast | bounded | longest call, ms: fast | bounded | result |",
             "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|"]
    for c in cells:
        t = "%s [%s; %s]" % (c["total"], c["low"], c["high"]) if c["total"] else "-"
        lines.append("| %s | %s | %d | %d | %d | %s | %s | %s | %s | %s | %s |" % (
            c["system"], c["mode"], c["segments"], c["calls"], c["hosts"], t, c["exit_fast_ms"], c["exit_bounded_ms"],
            c["longest_fast_ms"], c["longest_bounded_ms"], c["result"]))
    return "\n".join(lines)


def sample(host, arm, rnd, scale=1.0, noise=0.0, **over):
    k = 1 + noise * ((rnd * 7 + host * 3 + len(arm)) % 5 - 2)
    bounded = "bounded" in arm
    r = dict(system="linux", host=host, arm=arm, round=rnd, mode="early", segments=64, calls=1, bounded=bounded,
             freed=1000, late=0, window_ns=(1e5 if bounded else 9e6) * k * scale,
             exit_ns=(9e6 if bounded else 1e5) * k * scale, longest_ns=1e5, late_ns=0, next_window_ns=0,
             next_exit_ns=0, idle_rss=0, end_rss=100 << 20, got_before=0,
             got_window=10 if bounded else 1000, got_exit=990 if bounded else 0, got_next=0)
    r.update(over)
    return r


def data(bounded=1.0, again=1.0, hosts=6, **over):
    rows = []
    for h in range(1, hosts + 1):
        for i in range(ROUNDS):
            rows += [sample(h, "fast", i, noise=0.01), sample(h, "bounded", i, bounded * (1 + h / 1000), 0.01, **over),
                     sample(h, "again", i, again, 0.01)]
        rows += [sample(h, "diag-fast", 0), sample(h, "diag-bounded", 0, **over)]
    return rows


def selftest():
    word = lambda rows: judge(rows)[0]["result"].split(":")[0]
    assert word(data()) == "HOLDS"
    assert word(data(bounded=1.08)) == "BROKEN"
    assert word(data(again=1.05)) == "OPEN"
    assert word(data(end_rss=200 << 20)) == "BROKEN"
    assert word(data(end_rss=150 << 20)) == "HOLDS"
    assert word(data(got_exit=989)) == "NO DECISION"
    assert word(data(got_next=2)) == "HOLDS"
    assert word(data(got_next=3)) == "NO DECISION"
    assert word(data(got_window=1000, got_exit=0)) == "NO DECISION"
    late = data()
    for r in late:
        r.update(mode="late", calls=1024, next_exit_ns=2e7 if r["bounded"] else 1e6)
    assert word(late) == "BROKEN"
    assert outcome(judge(data())) == "ALL RULES HOLD in 1 cells"
    print("t721_derive selftest: ok")


def main(argv):
    if argv == ["--selftest"]:
        return selftest()
    rows = []
    for f in sorted(Path(argv[0]).glob("*.jsonl*")):
        system, host = f.name.split(".")[0].rsplit("-", 1)
        raw = f.read_bytes()
        for line in (gzip.decompress(raw) if f.suffix == ".gz" else raw).decode("utf-8").splitlines():
            rows.append(dict(json.loads(line), system=system, host=int(host)))
    cells = judge(rows)
    print(table(cells))
    print("\noutcome: " + outcome(cells))
    if "--check" in argv:
        text = Path(argv[argv.index("--check") + 1]).read_text(encoding="utf-8")
        assert table(cells) in text and outcome(cells) in text, "the report differs from the data"
    if "--csv" in argv:
        with open(argv[argv.index("--csv") + 1], "w", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, cells[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(cells)


if __name__ == "__main__":
    main(sys.argv[1:])
