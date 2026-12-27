#!/usr/bin/env python3
"""P693B digest derivation (Python stdlib only).

Inputs, in --logs: exactly Linux-1..3, each as <N>.csv (headerless:
rep,arm,stream,workers,blocks,wall_ns,thread_ns,minflt_vec,minflt_alloc,
minflt_free,minflt_drop,rss_end_kib,rss_peak_kib), <N>.mech.csv
(headerless: rep,mech,arm,flavor,detail - one mechanism readback row per
sample) and <N>.meta (key=value: sha, run, attempt, cpu, thp_enabled,
plus one sha256 per arm binary). Every timed sample must carry a mech
row whose (flavor, detail) proves the labelled mechanism ran (the same
oracle the workflow's sample step enforced live): production ->
sefer/primordial_thp=off, production-thp -> sefer/primordial_thp=on,
mi -> mimalloc/mi_version=<positive int>.

Derived, never hand-transcribed: medians per (host, arm) over the 9
timed repeats, wall/thread ratios (median numerator / median
denominator), RSS deltas, the preregistered flags, and the verdict are
computed here; every printed number is re-derived independently by
verify() from the raw samples and asserted before anything is written
or accepted by --check. The mech evidence table is committed evidence,
not a footnote. No causal claims are emitted; the verdicts are the
preregistered decision classes of docs/perf/P693B_PREREG.md only.
"""

import argparse
import csv
import io
import os
import sys

ARMS = ("production", "production-thp", "mi")
HOSTS = ["Linux-%d" % n for n in (1, 2, 3)]
SYSTEM = "Linux"
REPS = tuple(range(1, 10))
META_KEYS = ("sha", "run", "attempt", "cpu", "thp_enabled") + ARMS
COLS = ("rep", "arm", "stream", "workers", "blocks", "wall_ns", "thread_ns",
        "minflt_vec", "minflt_alloc", "minflt_free", "minflt_drop",
        "rss_end_kib", "rss_peak_kib")
MED_COLS = COLS[5:]
NUMERIC_COLS = ("rep", "stream", "workers", "blocks", "wall_ns",
                "thread_ns", "minflt_vec", "minflt_alloc", "minflt_free",
                "minflt_drop", "rss_end_kib", "rss_peak_kib")
MECH_COLS = ("rep", "mech", "arm", "flavor", "detail")
# The per-arm mechanism oracle (attempt evidence, read back from the
# allocator; the binary asserts the same property before it prints).
MECH_FOR = {
    "production": ("sefer", "primordial_thp=off"),
    "production-thp": ("sefer", "primordial_thp=on"),
}
BLOCKS = 1024
WORKERS = 1
STREAM = 0
PAIRS = (("production", "mi"), ("production-thp", "mi"),
         ("production-thp", "production"))
RSS_PAIRS = (("production-thp", "production"), ("production", "mi"))
FOLLOWUP_RATIO = 1.10
RSS_BOUND_KIB = 4096


class Reject(Exception):
    pass


def median(xs):
    s = sorted(xs)
    n = len(s)
    return float(s[n // 2]) if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def parse_sha(path, key, value):
    d = value.lower()
    if len(d) != 64 or set(d) - set("0123456789abcdef"):
        raise Reject("%s: %s not a sha256 digest" % (path, key))


def parse_meta(path):
    meta = {}
    with open(path, encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            line = raw.strip()
            if line and not line.startswith("#"):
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
    for k in ("cpu", "thp_enabled"):
        if not meta[k]:
            raise Reject("%s: %s must be nonempty" % (path, k))
    for k in ARMS:
        parse_sha(path, k, meta[k])
    return meta


def check_row(rec, where):
    arm = rec["arm"]
    if arm not in ARMS:
        raise Reject("%s: bad arm %r" % (where, arm))
    if rec["rep"] not in REPS:
        raise Reject("%s: timed rep must be 1..9" % where)
    if rec["stream"] != STREAM:
        raise Reject("%s: stream must be %d" % (where, STREAM))
    if rec["workers"] != WORKERS:
        raise Reject("%s: workers must be %d" % (where, WORKERS))
    if rec["blocks"] != BLOCKS:
        raise Reject("%s: blocks must be %d" % (where, BLOCKS))
    if rec["wall_ns"] <= 0 or rec["thread_ns"] <= 0:
        raise Reject("%s: timed row needs positive wall/thread" % where)
    for k in ("minflt_vec", "minflt_alloc", "minflt_free", "minflt_drop"):
        if rec[k] < 0:
            raise Reject("%s: %s must be nonnegative" % (where, k))
    if rec["rss_end_kib"] <= 0:
        raise Reject("%s: rss_end_kib must be positive" % where)
    if rec["rss_peak_kib"] < rec["rss_end_kib"]:
        raise Reject("%s: rss_peak_kib must be >= rss_end_kib" % where)


def check_mech(rec, where):
    arm, flavor, detail = rec["arm"], rec["flavor"], rec["detail"]
    if rec["rep"] not in REPS:
        raise Reject("%s: mech rep must be 1..9" % where)
    if arm not in ARMS:
        raise Reject("%s: bad mech arm %r" % (where, arm))
    if arm in MECH_FOR:
        want = MECH_FOR[arm]
        if (flavor, detail) != want:
            raise Reject("%s: inactive mech: %s must read %s=%s, got %s=%s"
                         % (where, arm, want[0], want[1], flavor, detail))
    elif flavor != "mimalloc" or not detail.startswith("mi_version="):
        raise Reject("%s: mi mech must read mimalloc/mi_version=<n>, "
                     "got %s=%s" % (where, flavor, detail))
    else:
        version = detail.partition("=")[2]
        if not version.isdigit() or int(version) <= 0:
            raise Reject("%s: mi_version must be a positive int, got %r"
                         % (where, detail))


def load(logdir):
    want = set()
    for h in HOSTS:
        for e in (".csv", ".mech.csv", ".meta"):
            want.add(h + e)
    extra = sorted(set(os.listdir(logdir)) - want)
    if extra:
        raise Reject("unexpected files in --logs: %s" % ", ".join(extra))
    for name in HOSTS:
        for e in (".csv", ".mech.csv", ".meta"):
            if not os.path.isfile(os.path.join(logdir, name + e)):
                raise Reject("missing %s%s in %s" % (name, e, logdir))
    metas = {}
    hosts = {}
    for name in HOSTS:
        metas[name] = parse_meta(os.path.join(logdir, name + ".meta"))
        rows = {}
        with open(os.path.join(logdir, name + ".csv"),
                  encoding="utf-8") as fh:
            for ln, raw in enumerate(fh, 1):
                line = raw.strip()
                if line:
                    f = line.split(",")
                    if len(f) != len(COLS):
                        raise Reject("%s.csv:%d: %d fields"
                                     % (name, ln, len(f)))
                    rec = dict(zip(COLS, f))
                    try:
                        for k in NUMERIC_COLS:
                            rec[k] = int(rec[k])
                    except (KeyError, ValueError) as exc:
                        raise Reject("%s.csv:%d: bad field (%s)"
                                     % (name, ln, exc))
                    check_row(rec, "%s.csv:%d" % (name, ln))
                    if (rec["rep"], rec["arm"]) in rows:
                        raise Reject("%s.csv:%d: duplicate sample rep=%d "
                                     "arm=%s" % (name, ln, rec["rep"],
                                                 rec["arm"]))
                    rows[(rec["rep"], rec["arm"])] = rec
        mech = {}
        with open(os.path.join(logdir, name + ".mech.csv"),
                  encoding="utf-8") as fh:
            for ln, raw in enumerate(fh, 1):
                line = raw.strip()
                if line:
                    f = line.split(",")
                    if len(f) != len(MECH_COLS):
                        raise Reject("%s.mech.csv:%d: %d fields"
                                     % (name, ln, len(f)))
                    rec = dict(zip(MECH_COLS, f))
                    try:
                        rec["rep"] = int(rec["rep"])
                    except ValueError as exc:
                        raise Reject("%s.mech.csv:%d: bad rep (%s)"
                                     % (name, ln, exc))
                    check_mech(rec, "%s.mech.csv:%d" % (name, ln))
                    if (rec["rep"], rec["arm"]) in mech:
                        raise Reject("%s.mech.csv:%d: duplicate mech "
                                     "rep=%d arm=%s"
                                     % (name, ln, rec["rep"], rec["arm"]))
                    mech[(rec["rep"], rec["arm"])] = (rec["flavor"],
                                                      rec["detail"])
        missing = set(rows) ^ set(mech)
        if missing:
            raise Reject("%s: samples without mech proof (or vice versa): "
                         "%s" % (name, sorted(missing)))
        for arm in ARMS:
            for rep in REPS:
                if (rep, arm) not in rows:
                    raise Reject("%s: incomplete timed series for %s: "
                                 "missing rep %d" % (name, arm, rep))
        hosts[name] = {"rows": rows, "mech": mech}
    shas = {m["sha"] for m in metas.values()}
    if len(shas) != 1:
        raise Reject("hosts disagree on run SHA: %s" % ", ".join(sorted(shas)))
    runs = {m["run"] for m in metas.values()}
    if len(runs) != 1 or "" in runs:
        raise Reject("hosts disagree on run id (or it is empty)")
    for k in ARMS:
        if len({metas[h][k] for h in HOSTS}) != 1:
            raise Reject("hosts disagree on %s binary sha256" % k)
    return hosts, metas


def derive(logdir):
    hosts, metas = load(logdir)
    report = {"sha": metas[HOSTS[0]]["sha"], "run": metas[HOSTS[0]]["run"],
              "per_host": {}}
    for name in HOSTS:
        rows = hosts[name]["rows"]
        med = {arm: {c: median([rows[(rep, arm)][c] for rep in REPS])
                     for c in MED_COLS}
               for arm in ARMS}
        ratios = {(num, den): {"wall": med[num]["wall_ns"]
                               / med[den]["wall_ns"],
                               "thread": med[num]["thread_ns"]
                               / med[den]["thread_ns"]}
                  for (num, den) in PAIRS}
        deltas = {(num, den): {c: int(med[num][c] - med[den][c])
                               for c in ("rss_end_kib", "rss_peak_kib")}
                  for (num, den) in RSS_PAIRS}
        flags = {
            "alloc_fault_signature_absent":
                med["production-thp"]["minflt_alloc"]
                >= med["production"]["minflt_alloc"],
            "rss_peak_bound_breached":
                deltas[("production-thp", "production")]["rss_peak_kib"]
                > RSS_BOUND_KIB,
            "rss_end_bound_breached":
                deltas[("production-thp", "production")]["rss_end_kib"]
                > RSS_BOUND_KIB,
            "wall_regression_vs_off":
                ratios[("production-thp", "production")]["wall"]
                > FOLLOWUP_RATIO,
            "premise": ratios[("production", "mi")]["wall"]
                > FOLLOWUP_RATIO,
            "closed": ratios[("production-thp", "mi")]["wall"]
                <= FOLLOWUP_RATIO,
            "reduced": ratios[("production-thp", "mi")]["wall"]
                < ratios[("production", "mi")]["wall"],
        }
        report["per_host"][name] = {
            "cpu": metas[name]["cpu"],
            "thp_enabled": metas[name]["thp_enabled"],
            "med": med, "ratios": ratios, "deltas": deltas,
            "flags": flags, "mech": hosts[name]["mech"],
            "rows": rows,
        }
    per_host = report["per_host"]
    all_flags = [per_host[h]["flags"] for h in HOSTS]
    premise_ok = all(f["premise"] for f in all_flags)
    if not premise_ok:
        verdict = ("PREMISE NOT REPRODUCED: wall production/mi is not "
                   "> %.2f on all 3 hosts; no gap-closing claim is "
                   "available" % FOLLOWUP_RATIO)
    elif all(f["closed"] for f in all_flags):
        verdict = "GAP CLOSED (wall axis)"
    elif all(f["reduced"] for f in all_flags):
        verdict = "GAP REDUCED, NOT CLOSED"
    else:
        verdict = "GAP NOT REDUCED"
    followup = []
    if all(f["wall_regression_vs_off"] for f in all_flags):
        followup.append("wall regression vs off on all 3 hosts")
    for h in HOSTS:
        f = per_host[h]["flags"]
        if f["alloc_fault_signature_absent"]:
            followup.append("alloc fault signature absent on %s" % h)
        if f["rss_peak_bound_breached"]:
            followup.append("RSS peak bound breached on %s" % h)
        if f["rss_end_bound_breached"]:
            followup.append("RSS end bound breached on %s" % h)
    report["verdict"] = verdict
    report["followup"] = followup
    return report


def build_csv(rep):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["system", "host", "cpu", "axis", "numerator", "denominator",
                "value", "flagged"])
    for host in HOSTS:
        h = rep["per_host"][host]
        for axis in ("wall", "thread"):
            for (num, den) in PAIRS:
                v = h["ratios"][(num, den)][axis]
                flagged = ((num, den) == ("production-thp", "production")
                           and v > FOLLOWUP_RATIO)
                w.writerow([SYSTEM, host, h["cpu"], axis, num, den,
                            "%.6f" % v, "yes" if flagged else "no"])
        for axis in ("rss_end_kib", "rss_peak_kib"):
            for (num, den) in RSS_PAIRS:
                v = h["deltas"][(num, den)][axis]
                flagged = ((num, den) == ("production-thp", "production")
                           and v > RSS_BOUND_KIB)
                w.writerow([SYSTEM, host, h["cpu"], axis, num, den,
                            "%d" % v, "yes" if flagged else "no"])
    return buf.getvalue()


def build_md(rep):
    out = ["# P693B digest (GENERATED by p693b/derive.py)", "",
           "Preregistration: `docs/perf/P693B_PREREG.md` (written before "
           "any run). One fresh process per sample; 3 fresh hosted-Linux "
           "hosts; arms rotated per repetition; 9 timed repeats per (host, "
           "arm). Per host: medians over the 9 repeats. Ratios: median "
           "numerator / median denominator. RSS: VmRSS/VmHWM after the "
           "worker joined (KiB). The mech line is the allocator's own "
           "readback proving the labelled mechanism ran (attempt oracle, "
           "not kernel acceptance); the workflow rejects a sample whose "
           "mech line contradicts its arm, and this script rejects a "
           "dataset missing any mech proof. No causal claims.", "",
           "run SHA: `%s`; attempt 1; run id: `%s`" % (rep["sha"],
                                                       rep["run"]), ""]
    out += ["## Linux verdict: %s" % rep["verdict"], ""]
    if rep["followup"]:
        out += ["Follow-up flags (preregistered in P693B_PREREG.md, "
                "measurements to investigate, never causal attributions):",
                ""]
        out += ["- %s" % f for f in rep["followup"]]
        out.append("")
    else:
        out += ["Follow-up flags: none.", ""]
    for host in HOSTS:
        h = rep["per_host"][host]
        out += ["## %s (%s; thp_enabled=%s)" % (host, h["cpu"],
                                                h["thp_enabled"]), "",
                "### Medians over reps 1..9, ALL arms", "",
                "| arm | wall_ns | thread_ns | minflt_vec | minflt_alloc | "
                "minflt_free | minflt_drop | rss_end_kib | rss_peak_kib |",
                "|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            m = h["med"][arm]
            out.append("| %s | %s |"
                       % (arm, " | ".join("%d" % m[c] for c in MED_COLS)))
        out += ["", "### Ratios (median numerator / median denominator)",
                "", "| axis | numerator | denominator | value |",
                "|---|---|---|---|"]
        for axis in ("wall", "thread"):
            for (num, den) in PAIRS:
                out.append("| %s | %s | %s | %.4f |"
                           % (axis, num, den,
                              h["ratios"][(num, den)][axis]))
        out += ["", "### RSS deltas (median numerator - median "
                "denominator, KiB)", "",
                "| axis | numerator | denominator | delta_kib |",
                "|---|---|---|---|"]
        for axis in ("rss_end_kib", "rss_peak_kib"):
            for (num, den) in RSS_PAIRS:
                out.append("| %s | %s | %s | %d |"
                           % (axis, num, den,
                              h["deltas"][(num, den)][axis]))
        out += ["", "### Mechanism evidence (one mech readback row per "
                "sample, committed evidence)", "",
                "| rep | arm | flavor | detail |",
                "|---|---|---|---|"]
        for rep_i in REPS:
            for arm in ARMS:
                flavor, detail = h["mech"][(rep_i, arm)]
                out.append("| %d | %s | %s | %s |" % (rep_i, arm, flavor,
                                                      detail))
        out.append("")
    return "\n".join(out) + "\n"


def verify(rep, csv_text, md_text):
    """Independent re-derivation of every printed number from the raw
    samples. Raises Reject on any mismatch: the script asserts the
    arithmetic it prints."""
    fresh = {}
    for host in HOSTS:
        rows = rep["per_host"][host]["rows"]
        for arm in ARMS:
            fresh[(host, arm)] = {c: median([rows[(r, arm)][c]
                                             for r in REPS])
                                  for c in MED_COLS}
    got = list(csv.reader(io.StringIO(csv_text)))
    want_header = ["system", "host", "cpu", "axis", "numerator",
                   "denominator", "value", "flagged"]
    if got[0] != want_header:
        raise Reject("csv header drifted: %r" % (got[0],))
    seen = 0
    for row in got[1:]:
        _system, host, _cpu, axis, num, den, value, _flagged = row
        if host not in HOSTS:
            raise Reject("csv row for unknown host %r" % host)
        if axis in ("wall", "thread"):
            col = "wall_ns" if axis == "wall" else "thread_ns"
            expect = fresh[(host, num)][col] / fresh[(host, den)][col]
            if value != "%.6f" % expect:
                raise Reject("csv %s ratio %s/%s on %s printed %r, "
                             "recomputed %r" % (axis, num, den, host, value,
                                                "%.6f" % expect))
        else:
            expect = int(fresh[(host, num)][axis]
                         - fresh[(host, den)][axis])
            if value != "%d" % expect:
                raise Reject("csv %s delta %s/%s on %s printed %r, "
                             "recomputed %r" % (axis, num, den, host, value,
                                                "%d" % expect))
        seen += 1
    if seen != len(HOSTS) * (len(PAIRS) * 2 + len(RSS_PAIRS) * 2):
        raise Reject("csv row count %d unexpected" % seen)
    for host in HOSTS:
        for arm in ARMS:
            f = fresh[(host, arm)]
            line = "| %s | %s |" % (arm, " | ".join("%d" % f[c]
                                                    for c in MED_COLS))
            if line not in md_text:
                raise Reject("md median row missing or drifted: %r" % line)
        for axis in ("wall", "thread"):
            col = "wall_ns" if axis == "wall" else "thread_ns"
            for (num, den) in PAIRS:
                expect = fresh[(host, num)][col] / fresh[(host, den)][col]
                row = "| %s | %s | %s | %.4f |" % (axis, num, den, expect)
                if row not in md_text:
                    raise Reject("md ratio row missing or drifted: %r"
                                 % row)
        for axis in ("rss_end_kib", "rss_peak_kib"):
            for (num, den) in RSS_PAIRS:
                expect = int(fresh[(host, num)][axis]
                             - fresh[(host, den)][axis])
                row = "| %s | %s | %s | %d |" % (axis, num, den, expect)
                if row not in md_text:
                    raise Reject("md delta row missing or drifted: %r"
                                 % row)
        if rep["verdict"] not in md_text:
            raise Reject("md verdict missing")


def main(argv=None):
    ap = argparse.ArgumentParser(description="P693B digest")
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
        verify(rep, csv_text, md_text)
        if args.check:
            mismatches = []
            for path, text, what in ((args.csv, csv_text, "csv"),
                                     (args.md, md_text, "md")):
                if not os.path.isfile(path):
                    mismatches.append("%s: missing file %s" % (what, path))
                else:
                    with open(path, encoding="utf-8") as fh:
                        if fh.read() != text:
                            mismatches.append("%s: %s differs from "
                                              "generated content"
                                              % (what, path))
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
