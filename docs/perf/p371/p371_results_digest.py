#!/usr/bin/env python3
"""P371 slow-path diagnostic digest tool (task #371; P395 §5.1 L2).

Reads the committed artifacts under ``docs/perf/p371/results/`` (repo-relative,
hard-coded; no machine paths), validates them fail-closed against the
pre-registered P371 contract, and prints a deterministic Markdown + CSV
digest to stdout.

Validation contract (any violation aborts with a nonzero exit code BEFORE
any digest output is produced):

1. Exactly the 10 cells ``{grow64,growmix,regrow,wild,phase} x {sefer,mi}``,
   each with exactly 10 rows.
2. ``rep`` is exactly the true integers 0..9 in every cell, each exactly once.
3. ``scenario`` and ``arm`` match the cell directory.
4. Sefer arm: all 13 ``slow_`` counters are true integers (``bool`` rejected).
5. mi arm: all 13 ``slow_`` counters are ``null`` and the scalar string
   ``slow_counter_scope`` metadata is present inside the
   ``slow_path_counters`` object.
6. Each cell's ``binary.sha256`` is exactly one line containing 64 hex SHA
   characters and the exact binary filename ``target/release/examples/g1_wild_judge``.
   Independent per-cell builds may have different hashes; all hashes are
   reported rather than requiring binary-byte equality.
7. P371 activation oracle, per Sefer row: the magazine cursor-event sum
   (refill-completed + hit-followed-by-discovery + miss-then-discovery-
   magazine + miss-short-refill + no-cursor-then-discovery-magazine) is
   nonzero; growth scenarios (``grow64``, ``growmix``, ``regrow``) must
   additionally show nonzero discovery (``slow_find_segment_calls``).

Digest: per-scenario/per-counter median/min/max over 10 reps, plus a
counter-share column: the counter's median event count as an unchanged
numerator over that scenario's median ``slow_find_segment_calls`` event count
as denominator (e.g. ``123/456 = 26.97%``; ``n/a (0 discovery)`` when the
denominator median is zero; the discovery counter itself is by definition
``100.00%``). The percent is derived from the raw ratio; numerator and
denominator are never reduced. These are event-population shares of the
observed instrumented counts, not avoided/saved fractions. Per-cell activation fraction
numerator/denominator is also reported, per-arm ``ns_per_op`` medians
and the sefer/mi ratio, explicitly tagged different-host/instrumented. On
full validation success the Markdown block is printed to stdout and the CSV
is written to the exact pre-registered path
``docs/perf/P371_SLOW_PATH_DIAGNOSTIC_RESULTS_summary.csv``; on any
violation neither is produced.

``--check-report FILE`` regenerates the digest and compares it byte-for-byte
against the block between the exact markers ``P371:DIGEST:BEGIN`` /
``P371:DIGEST:END`` in FILE; a mismatch is a nonzero exit.

Python 3 standard library only; suitable for ``python -B -I``.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

SCENARIOS = ("grow64", "growmix", "regrow", "wild", "phase")
ARMS = ("mi", "sefer")
GROWTH = ("grow64", "growmix", "regrow")
REPS = tuple(range(10))

MAG_KEYS = (
    "slow_cursor_hit_refill_completed",
    "slow_cursor_hit_followed_by_discovery",
    "slow_cursor_miss_then_discovery_magazine",
    "slow_cursor_miss_short_refill",
    "slow_no_cursor_then_discovery_magazine",
)
COUNTERS = (
    "slow_find_segment_calls",
    "slow_cursor_hits",
    "slow_cursor_misses",
    "slow_cursor_hit_alloc_completed",
    "slow_cursor_hit_refill_completed",
    "slow_cursor_hit_followed_by_discovery",
    "slow_cursor_miss_then_discovery_scalar",
    "slow_cursor_miss_then_discovery_magazine",
    "slow_cursor_miss_short_refill",
    "slow_cursor_miss_scalar_error_propagated",
    "slow_no_cursor_then_discovery_scalar",
    "slow_no_cursor_then_discovery_magazine",
    "slow_find_impl_forced_rescue_calls",
)

BLOCK_BEGIN = "P371:DIGEST:BEGIN"
BLOCK_END = "P371:DIGEST:END"


class FailClosed(Exception):
    """A validation violation; abort before producing digest output."""


def is_true_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def read_sha(path: str) -> str:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    lines = text.splitlines()
    if len(lines) != 1:
        raise FailClosed("binary.sha256 must contain exactly one line: %s" % path)
    import re
    match = re.fullmatch(
        r"([0-9a-fA-F]{64})[ \t]+target/release/examples/g1_wild_judge",
        lines[0],
    )
    if not match:
        raise FailClosed(
            "binary.sha256 line must be 64 hex characters followed by the exact binary filename: %s"
            % path
        )
    return match.group(1).lower()


def load_cell(scenario: str, arm: str) -> list:
    d = os.path.join(DATA_DIR, "%s-%s" % (scenario, arm))
    path = os.path.join(d, "raw.jsonl")
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for ln, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as e:
                raise FailClosed("%s:%d unparsable JSON: %s" % (path, ln, e))
    if len(rows) != 10:
        raise FailClosed("%s: expected exactly 10 rows, got %d" % (path, len(rows)))
    seen = set()
    for i, rec in enumerate(rows, 1):
        if rec.get("scenario") != scenario or rec.get("arm") != arm:
            raise FailClosed(
                "%s row %d: scenario/arm mismatch: %r/%r"
                % (path, i, rec.get("scenario"), rec.get("arm"))
            )
        rep = rec.get("rep")
        # True-int only: ``bool`` is an ``int`` subclass in Python, so a bare
        # ``rep in REPS`` would accept ``True`` as rep 1.
        if not (is_true_int(rep) and rep in REPS):
            raise FailClosed(
                "%s row %d: rep must be a true integer 0..9, got %r"
                % (path, i, rep)
            )
        if rep in seen:
            raise FailClosed("%s: duplicate rep %r" % (path, rep))
        seen.add(rep)
        spc = rec.get("slow_path_counters")
        if not isinstance(spc, dict):
            raise FailClosed("%s row %d: slow_path_counters not an object" % (path, i))
        if arm == "sefer":
            for k in COUNTERS:
                if not is_true_int(spc.get(k)):
                    raise FailClosed(
                        "%s row %d: %s not a true integer: %r" % (path, i, k, spc.get(k))
                    )
            mag = sum(spc[k] for k in MAG_KEYS)
            if mag == 0:
                raise FailClosed(
                    "%s row %d: activation oracle failed: 0 magazine cursor events"
                    % (path, i)
                )
            if scenario in GROWTH and spc["slow_find_segment_calls"] == 0:
                raise FailClosed(
                    "%s row %d: activation oracle failed: 0 discovery in a growth scenario"
                    % (path, i)
                )
        else:
            for k in COUNTERS:
                if k not in spc:
                    raise FailClosed("%s row %d: mi missing slow_ key %s" % (path, i, k))
                if spc[k] is not None:
                    raise FailClosed(
                        "%s row %d: mi must report null for %s: %r" % (path, i, k, spc[k])
                    )
            if not isinstance(spc.get("slow_counter_scope"), str):
                raise FailClosed(
                    "%s row %d: mi missing scalar slow_counter_scope" % (path, i)
                )
    if seen != set(REPS):
        raise FailClosed("%s: expected reps 0..9 exactly once, got %r" % (path, sorted(seen)))
    return rows


def median(vals):
    s = sorted(vals)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2  # statistical median: mean of the
    # two central values for even n


def fmt_med(m):
    # Even-sample medians can be integral floats or half-integers; preserve
    # exact counts and avoid scientific notation for large integral values.
    if isinstance(m, int) or (isinstance(m, float) and m.is_integer()):
        return "%d" % int(m)
    return "%.1f" % m


def expected_cell_names():
    return set(
        "%s-%s" % (scenario, arm) for scenario in SCENARIOS for arm in ARMS
    ) | {"README.md"}


def collect():
    # Exact expected directory set: no missing cells, no extra entries.
    actual = set(os.listdir(DATA_DIR))
    expected = expected_cell_names()
    if actual != expected:
        raise FailClosed(
            "results/ directory set mismatch: missing=%s extra=%s (expected "
            "exactly %d entries)"
            % (sorted(expected - actual), sorted(actual - expected), len(expected))
        )
    shas = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            name = "%s-%s" % (scenario, arm)
            shas[name] = read_sha(
                os.path.join(DATA_DIR, name, "binary.sha256")
            )
    cells = {}
    for scenario in SCENARIOS:
        for arm in ARMS:
            cells[(scenario, arm)] = load_cell(scenario, arm)
    return cells, shas


def build_digest(cells, shas):
    out = io.StringIO()
    w = out.write
    w("<!-- %s -->\n" % BLOCK_BEGIN)
    w("\n")
    w("Generated by `p371_results_digest.py`. Each cell's independently built binary SHA-256 is listed below; distinct hashes are permitted.\n")
    w("Slow-path counter populations are from the instrumented `bench-internals` build; ns_per_op comparisons are between DIFFERENT jobs/hosts and are instrumented - no paired or uninstrumented performance claim is made.\n")
    w("\n### Per-cell binary SHA-256\n\n")
    w("| cell | binary SHA-256 |\n| --- | --- |\n")
    for scenario in SCENARIOS:
        for arm in ARMS:
            name = "%s-%s" % (scenario, arm)
            w("| %s | `%s` |\n" % (name, shas[name]))
    w("\n")
    w("### Slow-path counters, sefer arm (median / min / max over 10 reps; "
      "share = counter median / scenario median slow_find_segment_calls, "
      "an event-population share, not an avoided/saved fraction)\n\n")
    w("| scenario | counter | median | min | max | min==max | event-population share of discovery (exact num/den; percent) |\n")
    w("| --- | --- | ---: | ---: | ---: | --- | --- |\n")
    for scenario in SCENARIOS:
        rows = cells[(scenario, "sefer")]
        disc_med = median([r["slow_path_counters"]["slow_find_segment_calls"]
                           for r in rows])
        for k in COUNTERS:
            vals = [r["slow_path_counters"][k] for r in rows]
            mn, mx = min(vals), max(vals)
            med = median(vals)
            if disc_med == 0:
                share = "n/a (0 discovery)"
            else:
                share = 100.0 * med / disc_med
                share_s = "%s/%s = %.2f%%" % (
                    fmt_med(med), fmt_med(disc_med), share
                )
            w("| %s | %s | %s | %d | %d | %s | %s |\n"
              % (scenario, k, fmt_med(med), mn, mx,
                 "yes" if mn == mx else "no", share_s if disc_med != 0 else share))
    w("\n")
    w("### Activation oracle fractions per cell (Sefer only; passing reps / 10; mi is not applicable)\n\n")
    w("| cell | fraction (passing reps / 10) | median discovery |\n")
    w("| --- | --- | ---: |\n")
    for scenario in SCENARIOS:
        for arm in ARMS:
            rows = cells[(scenario, arm)]
            if arm == "sefer":
                # The activation oracle is defined for the Sefer arm only:
                # the magazine cursor-event sum must be nonzero, and growth
                # scenarios must additionally show nonzero discovery. The
                # oracle requires the instrumented slow_ counters, which mi
                # must report as null (see load_cell), so no oracle exists
                # for mi — report that instead of counting nulls as passes.
                num = 0
                for r in rows:
                    spc = r["slow_path_counters"]
                    ok = sum(spc[k] for k in MAG_KEYS) > 0
                    if scenario in GROWTH:
                        ok = ok and spc["slow_find_segment_calls"] > 0
                    if ok:
                        num += 1
                den = len(rows)
                frac = "%d/%d" % (num, den)
                disc = median([r["slow_path_counters"]["slow_find_segment_calls"]
                               for r in rows])
                disc_s = fmt_med(disc)
            else:
                # Not applicable: mi counters are null by contract, so the
                # Sefer-only activation oracle cannot be evaluated for mi.
                frac = "not applicable (mi counters null)"
                disc_s = "n/a"
            w("| %s-%s | %s | %s |\n"
              % (scenario, arm, frac, disc_s))
    w("\n")
    w("### ns_per_op medians per arm (different jobs/hosts; non-paired; instrumented binary)\n\n")
    w("| scenario | sefer median | mi median | sefer/mi |\n")
    w("| --- | ---: | ---: | ---: |\n")
    for scenario in SCENARIOS:
        se = median([r["ns_per_op"] for r in cells[(scenario, "sefer")]])
        mi = median([r["ns_per_op"] for r in cells[(scenario, "mi")]])
        ratio = se / mi if mi else float("nan")
        w("| %s | %.3f | %.3f | %.4f |\n" % (scenario, se, mi, ratio))
    w("\n")
    w("<!-- %s -->\n" % BLOCK_END)
    return out.getvalue()


def build_csv(cells, shas):
    buf = io.StringIO()
    cw = csv.writer(buf, lineterminator="\n")
    cw.writerow(["cell", "binary_sha256"])
    for scenario in SCENARIOS:
        for arm in ARMS:
            cell = "%s-%s" % (scenario, arm)
            cw.writerow([cell, shas[cell]])
    cw.writerow([])
    cw.writerow(["scenario", "arm", "binary_sha256", "counter", "median", "min", "max",
                 "min_equals_max", "counter_share_num", "counter_share_den", "counter_share_pct"])
    for scenario in SCENARIOS:
        for arm in ARMS:
            rows = cells[(scenario, arm)]
            disc_med = None
            if arm == "sefer":
                disc_med = median([r["slow_path_counters"]
                                        ["slow_find_segment_calls"] for r in rows])
            for k in COUNTERS:
                vals = [r["slow_path_counters"][k] for r in rows]
                if not all(is_true_int(v) for v in vals):
                    cw.writerow([scenario, arm, shas["%s-%s" % (scenario, arm)], k,
                                 "null", "null", "null", "not applicable",
                                 "null", "null", "null"])
                    continue
                med = median(vals)
                if disc_med is None:
                    num = den = pct = ""
                elif disc_med == 0:
                    num = den = ""
                    pct = "n/a (0 discovery)"
                else:
                    num = int(med) if isinstance(med, float) and med.is_integer() else med
                    den = (int(disc_med) if isinstance(disc_med, float)
                           and disc_med.is_integer() else disc_med)
                    pct = "%.2f" % (100.0 * med / disc_med)
                cw.writerow([scenario, arm, shas["%s-%s" % (scenario, arm)], k,
                             med, min(vals), max(vals),
                             "yes" if min(vals) == max(vals) else "no",
                             num, den, pct])
    cw.writerow([])
    cw.writerow(["scenario", "sefer_ns_per_op_median", "mi_ns_per_op_median",
                 "sefer_per_mi", "note"])
    for scenario in SCENARIOS:
        se = median([r["ns_per_op"] for r in cells[(scenario, "sefer")]])
        mi = median([r["ns_per_op"] for r in cells[(scenario, "mi")]])
        cw.writerow([scenario, "%.3f" % se, "%.3f" % mi,
                     "%.4f" % (se / mi if mi else float("nan")),
                     "different jobs/hosts, non-paired, instrumented"])
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check-report", metavar="FILE",
                    help="verify the generated digest block byte-for-byte "
                         "against the markers in FILE")
    args = ap.parse_args()
    try:
        cells, shas = collect()
    except FailClosed as e:
        # Fail closed BEFORE any digest output.
        sys.stderr.write("p371_results_digest: FAIL-CLOSED: %s\n" % e)
        return 1
    block = build_digest(cells, shas)
    if args.check_report:
        with open(args.check_report, "r", encoding="utf-8", newline="") as fh:
            report = fh.read()
        begin = "<!-- %s -->" % BLOCK_BEGIN
        endm = "<!-- %s -->" % BLOCK_END
        # Stable comparison: exactly ONE begin and ONE end marker, begin
        # strictly before end. Ambiguous or extra markers fail closed.
        nb, ne = report.count(begin), report.count(endm)
        b = report.find(begin)
        e = report.find(endm)
        if nb != 1 or ne != 1 or not (0 <= b < e):
            sys.stderr.write(
                "p371_results_digest: FAIL: expected exactly one properly "
                "ordered %s/%s pair in %s (found %d begin, %d end)\n"
                % (BLOCK_BEGIN, BLOCK_END, args.check_report, nb, ne))
            return 1
        embedded_end = e + len(endm)
        if report[embedded_end:embedded_end + 1] == "\n":
            embedded_end += 1
        embedded = report[b:embedded_end]
        if embedded != block:
            sys.stderr.write("p371_results_digest: FAIL: embedded block differs "
                             "byte-for-byte from the generated digest\n")
            return 1
        sys.stdout.write("p371_results_digest: report block OK\n")
        return 0
    sys.stdout.write(block)
    sys.stdout.write("\n")
    # CSV is written to its exact pre-registered path ONLY after every
    # validation above has passed.
    csv_path = os.path.normpath(
        os.path.join(os.path.dirname(DATA_DIR), "..",
                     "P371_SLOW_PATH_DIAGNOSTIC_RESULTS_summary.csv"))
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(build_csv(cells, shas))
    sys.stdout.write("p371_results_digest: CSV written to %s\n" % csv_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
