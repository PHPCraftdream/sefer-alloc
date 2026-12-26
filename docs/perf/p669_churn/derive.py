#!/usr/bin/env python3
"""P669 churn digest derivation (Python stdlib only).

Inputs, in --logs: exactly Linux-1..3 and Windows-1..3, each as
<N>.csv (headerless: rep,arm,cell,stream,workers,blocks,wall_ns,
work_ns,claims,keeps) and <N>.meta (key=value: sha, run, attempt,
cpu, plus one sha256 per arm binary). Rep 0 rows carry
diag-production/diag-production-fast only, untimed with counters;
reps 1..9 carry production/production-fast/mi only, clean (counters 0).
Derived, never hand-transcribed: every printed ratio and the follow-up
flags are asserted by the script. No causal claims are emitted; the
only verdict is "merits follow-up" per docs/perf/P669_CHURN_PREREG.md.
"""

import argparse
import csv
import io
import math
import os
import sys

ARMS = ("production", "production-fast", "mi")
DIAG_ARMS = ("diag-production", "diag-production-fast")
SEFER_ARMS = ("production", "production-fast")
CELLS = ("short", "churn", "control", "pending")
STREAMS = (0, 1, 2)
REPS = (1, 2, 3, 4, 5, 6, 7, 8, 9)
FILES = ["%s-%d" % (s, n) for s in ("Linux", "Windows") for n in (1, 2, 3)]
META_KEYS = ("sha", "run", "attempt", "cpu") + ARMS + DIAG_ARMS
COLS = ("rep", "arm", "cell", "stream", "workers", "blocks",
        "wall_ns", "work_ns", "claims", "keeps")
FOLLOWUP_RATIO = 1.10


class Reject(Exception):
    pass


def median(xs):
    s = sorted(xs)
    n = len(s)
    return float(s[n // 2]) if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def parse_meta(path):
    meta = {}
    with open(path, encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise Reject("%s:%d: expected key=value" % (path, ln))
            k, _, v = line.partition("=")
            k, v = k.strip(), v.strip()
            if k in meta:
                raise Reject("%s:%d: duplicate key %r" % (path, ln, k))
            meta[k] = v
    for k in META_KEYS:
        if k not in meta:
            raise Reject("%s: missing key %r" % (path, k))
    if meta["attempt"] != "1":
        raise Reject("%s: attempt must be 1" % path)
    for k in ARMS + DIAG_ARMS:
        d = meta[k].lower()
        if len(d) != 64 or set(d) - set("0123456789abcdef"):
            raise Reject("%s: %s not a sha256 digest" % (path, k))
    return meta


def check_row(rec, where):
    arm, cell = rec["arm"], rec["cell"]
    if arm not in ARMS + DIAG_ARMS or cell not in CELLS:
        raise Reject("%s: bad arm %r or cell %r" % (where, arm, cell))
    if rec["stream"] not in STREAMS:
        raise Reject("%s: stream must be 0..2" % where)
    is_diag = rec["rep"] == 0
    if is_diag:
        if arm not in DIAG_ARMS:
            raise Reject("%s: rep 0 must be a diag arm" % where)
        if rec["wall_ns"] != 0 or rec["work_ns"] != 0:
            raise Reject("%s: diag row untimed" % where)
    else:
        if rec["rep"] not in REPS:
            raise Reject("%s: timed rep must be 1..9" % where)
        if arm not in ARMS:
            raise Reject("%s: timed rep must be production/production-fast/mi"
                         % where)
        if rec["claims"] != 0 or rec["keeps"] != 0:
            raise Reject("%s: timed row counters must be 0" % where)
        if rec["wall_ns"] <= 0 or rec["work_ns"] <= 0:
            raise Reject("%s: timed row needs positive wall/work" % where)
    want_workers = 64 if cell == "churn" else 1
    if rec["workers"] != want_workers:
        raise Reject("%s: %s workers must be %d, got %d"
                     % (where, cell, want_workers, rec["workers"]))
    if cell in ("control", "pending"):
        if rec["blocks"] != 16384:
            raise Reject("%s: %s blocks must be 16384, got %d"
                         % (where, cell, rec["blocks"]))
    elif rec["blocks"] != rec["workers"] * 1024:
        raise Reject("%s: blocks must be workers x 1024" % where)
    if is_diag:
        if cell in ("short", "churn"):
            if rec["claims"] != rec["workers"]:
                raise Reject("%s: inactive diag: %s claims %d != workers %d"
                             % (where, cell, rec["claims"],
                                rec["workers"]))
        elif cell == "pending":
            if rec["keeps"] < 2:
                raise Reject("%s: inactive diag: pending keeps %d < 2"
                             % (where, rec["keeps"]))
        else:  # control: keeps 0; claims MAY be positive
            if rec["keeps"] != 0:
                raise Reject("%s: control diag keeps must be 0" % where)


def load(logdir):
    for name in FILES:
        if not (os.path.isfile(os.path.join(logdir, name + ".csv"))
                and os.path.isfile(os.path.join(logdir, name + ".meta"))):
            raise Reject("missing %s.csv/.meta in %s" % (name, logdir))
    extra = sorted(set(os.listdir(logdir)) - {f + e for f in FILES
                                              for e in (".csv", ".meta")})
    if extra:
        raise Reject("unexpected files in --logs: %s" % ", ".join(extra))
    hosts, metas = {}, {}
    for name in FILES:
        metas[name] = parse_meta(os.path.join(logdir, name + ".meta"))
        rows = []
        with open(os.path.join(logdir, name + ".csv"), encoding="utf-8") as fh:
            for ln, raw in enumerate(fh, 1):
                line = raw.strip()
                if not line:
                    continue
                f = line.split(",")
                if len(f) != len(COLS):
                    raise Reject("%s.csv:%d: %d fields" % (name, ln, len(f)))
                rec = dict(zip(COLS, f))
                try:
                    for k in ("rep", "stream", "workers", "blocks",
                              "wall_ns", "work_ns", "claims", "keeps"):
                        rec[k] = int(rec[k])
                except (KeyError, ValueError) as exc:
                    raise Reject("%s.csv:%d: bad field (%s)" % (name, ln, exc))
                check_row(rec, "%s.csv:%d" % (name, ln))
                rows.append(rec)
        hosts[name] = rows
    # same run SHA and the same nonempty run id across ALL hosts
    shas = {m["sha"] for m in metas.values()}
    if len(shas) != 1:
        raise Reject("hosts disagree on run SHA: %s" % ", ".join(sorted(shas)))
    runs = {m["run"] for m in metas.values()}
    if len(runs) != 1 or "" in runs:
        raise Reject("hosts disagree on run id (or it is empty)")
    # the five binary hashes are compared WITHIN each OS only: Linux and
    # Windows binaries legitimately differ
    for system in ("Linux", "Windows"):
        hs = [n for n in FILES if n.startswith(system + "-")]
        for k in ARMS + DIAG_ARMS:
            if len({metas[h][k] for h in hs}) != 1:
                raise Reject("%s hosts disagree on %s binary sha256"
                             % (system, k))
    return hosts, metas


def collect(rows):
    """Medians per (arm, cell, stream) and diag counters, after exact-set
    and duplicate checks."""
    med, diag, keys = {}, {}, set()
    for r in rows:
        key = (r["arm"], r["cell"], r["stream"])
        if (key, r["rep"]) in keys:
            raise Reject("duplicate row %s rep %d" % (key, r["rep"]))
        keys.add((key, r["rep"]))
        if r["rep"] == 0:
            diag[key] = (r["claims"], r["keeps"])
        else:
            med.setdefault(key, {"wall": [], "work": []})
            med[key]["wall"].append(r["wall_ns"])
            med[key]["work"].append(r["work_ns"])
    for arm in ARMS:
        for cell in CELLS:
            for s in STREAMS:
                k = (arm, cell, s)
                if k not in med:
                    raise Reject("missing timed rows for %s" % (k,))
                for axis in ("wall", "work"):
                    if len(med[k][axis]) != len(REPS):
                        raise Reject("incomplete %s %s: %d samples"
                                     % (k, axis, len(med[k][axis])))
    for arm in DIAG_ARMS:
        for cell in CELLS:
            for s in STREAMS:
                if (arm, cell, s) not in diag:
                    raise Reject("missing diagnostic for %s"
                                 % ((arm, cell, s),))
    return {k: {a: median(v[a]) for a in ("wall", "work")}
            for k, v in med.items()}, diag


def derive(logdir):
    hosts, metas = load(logdir)
    per_host, report = {}, {"sha": metas[FILES[0]]["sha"],
                            "hosts": {}, "systems": sorted(
                                {n.rsplit("-", 1)[0] for n in FILES})}
    for host in FILES:
        med, diag = collect(hosts[host])
        wall = {(c, s): {a: med[(a, c, s)]["wall"] / med[("mi", c, s)]["wall"]
                         for a in ARMS} for c in CELLS for s in STREAMS}
        work = {s: {a: med[(a, "pending", s)]["work"]
                    / med[(a, "control", s)]["work"] for a in ARMS}
                for s in STREAMS}
        gw = {c: {a: gmean([wall[(c, s)][a] for s in STREAMS]) for a in ARMS}
              for c in CELLS}
        gk = {a: gmean([work[s][a] for s in STREAMS]) for a in ARMS}
        flag_w = {(c, a): gw[c][a] > FOLLOWUP_RATIO
                  for c in ("short", "churn") for a in SEFER_ARMS}
        flag_k = {a: gk[a] > FOLLOWUP_RATIO for a in SEFER_ARMS}
        per_host[host] = (metas[host]["cpu"], med, diag, wall, work, gw, gk,
                          flag_w, flag_k)
    # follow-up: > 1.10 on ALL 3 hosts of the OS
    sys_hosts = {sys: [h for h in FILES if h.rsplit("-", 1)[0] == sys]
                 for sys in report["systems"]}
    report["flags"] = {}
    for sys, hs in sys_hosts.items():
        fw = {(c, a): all(per_host[h][7][(c, a)] for h in hs)
              for c in ("short", "churn") for a in SEFER_ARMS}
        fk = {a: all(per_host[h][8][a] for h in hs) for a in SEFER_ARMS}
        report["flags"][sys] = (fw, fk)
    report["per_host"] = per_host
    return report


def build_csv(rep):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["system", "host", "cpu", "axis", "cell", "arm", "stream",
                "ratio", "followup"])
    for host, (cpu, _, _, wall, work, _, _, _, _) in rep["per_host"].items():
        sys = host.rsplit("-", 1)[0]
        fw, fk = rep["flags"][sys]
        for (cell, s), arms in sorted(wall.items()):
            for a, v in arms.items():
                w.writerow([sys, host, cpu, "wall", cell, a, s, "%.6f" % v,
                            "yes" if fw.get((cell, a)) else "no"])
        for s, arms in sorted(work.items()):
            for a, v in arms.items():
                w.writerow([sys, host, cpu, "work", "pending/control", a, s,
                            "%.6f" % v, "yes" if fk.get(a) else "no"])
    return buf.getvalue()


def build_md(rep):
    out = ["# P669 churn digest (GENERATED by p669_churn/derive.py)", "",
           "Preregistration: `docs/perf/P669_CHURN_PREREG.md`. Both timing "
           "axes are reported for ALL cells and arms. Ratios: wall = arm/"
           "`mi` median of wall_ns; work = `pending`/`control` median of "
           "work_ns within the SAME arm. Per host: geometric mean across "
           "streams (allocation size orders) of ratios of medians over the "
           "9 timed repeats. Follow-up flag: ratio > %.2f on **all 3 hosts "
           "of the OS**, flagged only for short/churn wall (Sefer arms vs "
           "mi) and Sefer work pending/control. No causal claims."
           % FOLLOWUP_RATIO, "", "run SHA: `%s`; attempt 1" % rep["sha"], ""]
    for sys in rep["systems"]:
        fw, fk = rep["flags"][sys]
        flags = ["wall %s/%s" % (c, a) for (c, a), ok in fw.items() if ok] + \
                ["work %s" % a for a, ok in fk.items() if ok]
        out += ["## %s" % sys, "",
                "### Verdict: %s" % ("MERITS FOLLOW-UP: " + "; ".join(flags)
                                     if flags else "NO FOLLOW-UP"), "",
                "Flag marks a measurement for follow-up only, never a "
                "causal claim.", ""]
    for host, (cpu, med, diag, wall, work, gw, gk, _, _) in \
            sorted(rep["per_host"].items()):
        out += ["## %s (%s)" % (host, cpu), "",
                "### Medians over reps 1..9, ns (wall / work), ALL cells "
                "and arms", "",
                "| arm | cell | stream | wall median | work median |",
                "|---|---|---|---|---|"]
        for arm in ARMS:
            for cell in CELLS:
                for s in STREAMS:
                    m = med[(arm, cell, s)]
                    out.append("| %s | %s | %d | %d | %d |"
                               % (arm, cell, s, m["wall"], m["work"]))
        out += ["", "### Wall ratios (arm/mi), gmean across streams", "",
                "| cell | arm | s0 | s1 | s2 | gmean |", "|---|---|---|---|"
                "---|---|"]
        for cell in CELLS:
            for arm in ARMS:
                ws = ["%.4f" % wall[(cell, s)][arm] for s in STREAMS]
                out.append("| %s | %s | %s | %.4f |"
                           % (cell, arm, " | ".join(ws), gw[cell][arm]))
        out += ["", "### Work ratios (pending/control, same arm), gmean "
                "across streams", "",
                "| arm | s0 | s1 | s2 | gmean |", "|---|---|---|---|---|"]
        for arm in ARMS:
            ws = ["%.4f" % work[s][arm] for s in STREAMS]
            out.append("| %s | %s | %.4f |"
                       % (arm, " | ".join(ws), gk[arm]))
        out += ["", "### Counter evidence (rep 0 diagnostics; claims "
                "counts successful registry heap leases; keeps counts "
                "distinct ordinary find_segment_with_free passes with at "
                "least one Large Keep, never slots)",
                "", "| arm | cell | stream | claims | keeps | oracle |",
                "|---|---|---|---|---|---|"]
        for arm in DIAG_ARMS:
            for cell in CELLS:
                for s in STREAMS:
                    p, k = diag[(arm, cell, s)]
                    oracle = ("claims == workers"
                              if cell in ("short", "churn") else
                              "keeps >= 2" if cell == "pending" else
                              "keeps == 0 (claims may be positive)")
                    out.append("| %s | %s | %d | %d | %d | %s |"
                               % (arm, cell, s, p, k, oracle))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="P669 churn digest")
    ap.add_argument("--logs", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--md", required=True)
    ap.add_argument("--check", action="store_true",
                    help="compare existing saved outputs against freshly "
                         "generated strings; returns WITHOUT writing")
    args = ap.parse_args(argv)
    try:
        rep = derive(args.logs)
        csv_text, md_text = build_csv(rep), build_md(rep)
        if args.check:
            # --check: compare EXISTING saved files against the freshly
            # generated strings, then return WITHOUT writing anything
            mismatches = []
            for path, text, what in ((args.csv, csv_text, "csv"),
                                     (args.md, md_text, "md")):
                if not os.path.isfile(path):
                    mismatches.append("%s: missing file %s" % (what, path))
                else:
                    with open(path, encoding="utf-8") as fh:
                        if fh.read() != text:
                            mismatches.append("%s: %s differs from generated "
                                              "content" % (what, path))
            if mismatches:
                print("REJECTED: --check mismatch: %s"
                      % "; ".join(mismatches), file=sys.stderr)
                return 2
            print("check OK: saved csv and md match the generated content")
            return 0
    except Reject as exc:
        print("REJECTED: %s" % exc, file=sys.stderr)
        return 2
    for path, text in ((args.csv, csv_text), (args.md, md_text)):
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
